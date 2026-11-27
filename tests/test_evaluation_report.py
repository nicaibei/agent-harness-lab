"""Offline tests for run aggregation and failure classification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from evals.report import build_report, classify_run, write_report


def _write_run(root: Path, run_id: str, **fields: object) -> None:
    run_dir = root / run_id
    run_dir.mkdir()
    base = {
        "run_id": run_id,
        "task_id": "task-a",
        "finished_at": f"2026-11-06T00:00:{run_id[-2:]}+00:00",
        "completed": True,
        "tests_passed": True,
        "diff": "diff",
        "test_runs": [],
        "events": [],
    }
    base.update(fields)
    (run_dir / "run.json").write_text(json.dumps(base), encoding="utf-8")


def test_classify_run_separates_model_and_test_failures() -> None:
    assert classify_run({"run_id": "a", "task_id": "t", "completed": True, "tests_passed": True}) == "success"
    assert classify_run({"run_id": "b", "task_id": "t", "completed": True, "tests_passed": False}) == "test_failure"
    assert classify_run(
        {
            "run_id": "c",
            "task_id": "t",
            "completed": False,
            "tests_passed": False,
            "execution_error": "OpenAIConnectionError: Connection error",
        }
    ) == "model_error"


@pytest.mark.parametrize("test_run", [
    {"success": False, "failure_class": "evaluator"},
    '{"success": false, "failure_class": "evaluator"}',
])
@pytest.mark.parametrize("tests_passed", [True, False])
def test_explicit_evaluator_failure_takes_precedence(test_run, tests_passed) -> None:
    report = {"run_id": "a", "task_id": "t", "completed": True,
              "tests_passed": tests_passed, "test_runs": ["{broken", None, test_run]}
    assert classify_run(report) == "evaluator_error"


@pytest.mark.parametrize("test_runs", [None, "invalid", ["{broken", None, "[]"]])
def test_missing_or_malformed_test_records_keep_legacy_classification(test_runs) -> None:
    report = {"run_id": "a", "task_id": "t", "completed": True,
              "tests_passed": False, "test_runs": test_runs}
    assert classify_run(report) == "test_failure"


def test_evaluator_failure_is_counted_but_excluded_from_valid_attempts(tmp_path: Path) -> None:
    _write_run(tmp_path, "run-01")
    _write_run(tmp_path, "run-02", test_runs=['{"failure_class": "evaluator"}'])
    report = build_report(tmp_path)
    assert report["attempt_count"] == 2
    assert report["category_counts"] == {"evaluator_error": 1, "success": 1}
    assert report["valid_attempt_count"] == 1
    assert report["valid_success_rate"] == 1.0
    assert report["task_summaries"]["task-a"]["latest_valid_attempt"]["run_id"] == "run-01"


def test_incomplete_new_test_evidence_is_excluded_from_valid_attempts(tmp_path: Path) -> None:
    _write_run(tmp_path, "run-01")
    _write_run(tmp_path, "run-02", tests_passed=False, test_evidence_status="incomplete")
    report = build_report(tmp_path)
    assert report["attempt_count"] == 2
    assert report["category_counts"] == {"incomplete_test_evidence": 1, "success": 1}
    assert report["valid_attempt_count"] == 1


def test_inconsistent_new_test_evidence_is_excluded() -> None:
    report = {"run_id": "a", "task_id": "t", "completed": True, "tests_passed": True,
              "test_evidence_status": "complete", "test_runs": ['{"success": false}']}
    assert classify_run(report) == "incomplete_test_evidence"


def test_malformed_versioned_run_is_an_invalid_artifact() -> None:
    report = {"schema_version": "run.v1", "run_id": "a", "task_id": "t",
              "completed": True, "tests_passed": True}
    assert classify_run(report) == "invalid_artifact"


def test_build_report_keeps_all_attempts_and_selects_latest_valid(tmp_path: Path) -> None:
    _write_run(tmp_path, "run-01", finished_at="2026-11-06T00:00:01+00:00")
    _write_run(
        tmp_path,
        "run-02",
        finished_at="2026-11-06T00:00:02+00:00",
        completed=False,
        tests_passed=False,
        execution_error="OpenAIConnectionError: Connection error",
    )
    _write_run(
        tmp_path,
        "run-03",
        task_id="task-b",
        finished_at="2026-11-06T00:00:03+00:00",
        tests_passed=False,
    )

    report = build_report(tmp_path)

    assert report["attempt_count"] == 3
    assert report["category_counts"] == {"model_error": 1, "success": 1, "test_failure": 1}
    assert report["success_count"] == 1
    assert report["attempt_success_rate"] == 1 / 3
    assert report["valid_attempt_count"] == 2
    assert report["valid_success_count"] == 1
    assert report["task_summaries"]["task-a"]["attempt_count"] == 2
    assert report["task_summaries"]["task-a"]["latest_valid_attempt"]["category"] == "success"
    assert report["task_summaries"]["task-b"]["latest_valid_attempt"]["category"] == "test_failure"


def test_write_report_creates_json_and_markdown(tmp_path: Path) -> None:
    report = build_report(tmp_path / "runs")
    json_path, markdown_path = write_report(report, tmp_path / "reports")

    assert json_path.is_file()
    assert markdown_path.is_file()
    assert "Agent Harness" in markdown_path.read_text(encoding="utf-8")
