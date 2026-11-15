"""Offline tests for repeated Recovery reporting."""

import json
from pathlib import Path

import pytest

from evals.repeat_report import build_report, render_markdown
from evals.test_evidence import summarize_test_evidence


def _write_run(root: Path, run_id: str, diff: str, first: bool, last: bool) -> None:
    run_dir = root / run_id
    run_dir.mkdir()
    report = {
        "run_id": run_id,
        "task_id": "task-repeat",
        "completed": True,
        "tests_passed": last,
        "diff": diff,
        "test_runs": [json.dumps({"success": first}), json.dumps({"success": last})],
        "events": [
            {"event": "policy_decision", "decision": "deny"},
            {"event": "recovery_failure", "tool": "ls"},
        ],
    }
    (run_dir / "run.json").write_text(json.dumps(report), encoding="utf-8")


def test_repeat_report_tracks_variance_without_merging_tasks(tmp_path: Path) -> None:
    _write_run(tmp_path, "one", "abc", False, True)
    _write_run(tmp_path, "two", "abcdef", False, True)

    report = build_report(tmp_path, "task-repeat")

    assert report["run_count"] == 2
    assert report["final_successes"] == 2
    assert report["recovered_after_failure"] == 2
    assert report["diff_chars"] == {"min": 3, "max": 6, "mean": 4.5}
    assert report["exploration_errors"] == 2
    assert "重复 Recovery" in render_markdown(report)


def test_repeat_report_preserves_uncertain_test_history(tmp_path: Path) -> None:
    _write_run(tmp_path, "one", "abc", False, True)
    path = tmp_path / "one" / "run.json"
    artifact = json.loads(path.read_text(encoding="utf-8"))
    artifact["test_runs"] = [
        {"success": False},
        '{"success": false, "failure_class": "evaluator"}',
        {"success": True},
    ]
    path.write_text(json.dumps(artifact), encoding="utf-8")
    report = build_report(tmp_path, "task-repeat")
    assert report["runs"][0]["first_test_passed"] is False
    assert report["runs"][0]["recovered_after_failure"] is None
    assert report["evaluator_failure_runs"] == 1
    assert report["transition_unknown_runs"] == 1
    assert "不等于正式 Recovery 成功" in render_markdown(report)


@pytest.mark.parametrize("records", [None, [], [None], [{"success": False}, "broken", {"success": True}],
                                  [{"success": False}, {"success": "true"}]])
def test_incomplete_test_records_do_not_imply_transition(records) -> None:
    evidence = summarize_test_evidence(records)
    assert evidence["test_records_complete"] is False
    assert evidence["recovered_after_failure"] is None
