"""Tests for deterministic baseline behavior that does not require an API key."""

import json
import subprocess
from pathlib import Path

import pytest

from agent_app.baseline import (
    DEFAULT_PROJECT,
    _build_diff,
    _create_test_tool,
    _save_run_artifacts,
    _snapshot_files,
    run_task,
)
from harness.schema import validate_run_report


def _valid_run_report(**overrides):
    report = {
        "schema_version": "run.v1",
        "run_id": "run-1",
        "task_id": "task-1",
        "scenario": "baseline",
        "completed": False,
        "tests_passed": False,
        "execution_error": None,
        "test_runs": [],
        "diff": "",
        "events": [],
        "replay": {"schema_version": "replay.v1"},
    }
    report.update(overrides)
    return report


def test_run_schema_validator_reports_missing_and_malformed_fields() -> None:
    assert validate_run_report(_valid_run_report()) == []
    invalid = validate_run_report({"schema_version": "run.v1", "completed": "yes", "events": [None]})
    assert "missing required fields" in invalid[0]
    assert any("completed" in error for error in invalid)
    assert any("events[0]" in error for error in invalid)


@pytest.mark.parametrize("exit_code, failure_class", [(0, None), (1, "test"), (2, "evaluator"), (3, "evaluator"), (4, "evaluator"), (5, "evaluator")])
def test_test_tool_classifies_pytest_exit_codes(tmp_path, monkeypatch, exit_code, failure_class) -> None:
    monkeypatch.setattr(
        "agent_app.baseline.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], exit_code, "output", ""),
    )
    result = json.loads(_create_test_tool(tmp_path).invoke({}))
    assert result["success"] is (exit_code == 0)
    assert result.get("failure_class") == failure_class


def test_test_tool_classifies_start_failure_and_preserves_timeout(tmp_path, monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise OSError("cannot start")

    monkeypatch.setattr("agent_app.baseline.subprocess.run", fail)
    result = json.loads(_create_test_tool(tmp_path).invoke({}))
    assert result["exit_code"] == 127
    assert result["failure_class"] == "evaluator"

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 120)

    monkeypatch.setattr("agent_app.baseline.subprocess.run", timeout)
    result = json.loads(_create_test_tool(tmp_path).invoke({}))
    assert result == {"success": False, "exit_code": 124, "output": "Tests timed out after 120 seconds."}


def test_snapshot_and_diff_report_changed_created_and_deleted_files(tmp_path: Path) -> None:
    (tmp_path / "changed.py").write_text("value = 1\n", encoding="utf-8")
    (tmp_path / "deleted.py").write_text("remove me\n", encoding="utf-8")
    before = _snapshot_files(tmp_path)

    (tmp_path / "changed.py").write_text("value = 2\n", encoding="utf-8")
    (tmp_path / "created.py").write_text("new file\n", encoding="utf-8")
    (tmp_path / "deleted.py").unlink()
    after = _snapshot_files(tmp_path)

    diff = _build_diff(before, after)

    assert "--- a/changed.py" in diff
    assert "+value = 2" in diff
    assert "--- /dev/null" in diff
    assert "+++ b/created.py" in diff
    assert "--- a/deleted.py" in diff
    assert "+++ /dev/null" in diff


def test_snapshot_ignores_test_runner_caches(tmp_path: Path) -> None:
    cache_file = tmp_path / ".pytest_cache" / "v" / "cache" / "nodeids"
    cache_file.parent.mkdir(parents=True)
    cache_file.write_text("[]", encoding="utf-8")
    source_file = tmp_path / "calculator.py"
    source_file.write_text("value = 1\n", encoding="utf-8")

    snapshot = _snapshot_files(tmp_path)

    assert snapshot == {"calculator.py": "value = 1\n"}


def test_missing_deepseek_key_error_only_names_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agent_app.baseline.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY") as error:
        run_task("test issue", DEFAULT_PROJECT)

    assert "sk-" not in str(error.value)


def test_missing_deepseek_model_error_names_environment_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("agent_app.baseline.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)

    with pytest.raises(RuntimeError, match="DEEPSEEK_MODEL") as error:
        run_task("test issue", DEFAULT_PROJECT)

    assert "deepseek-reasoner" not in str(error.value)


def test_save_run_artifacts_recreates_a_missing_run_directory(tmp_path: Path) -> None:
    run_dir = tmp_path / "deleted" / "run"

    _save_run_artifacts(run_dir, _valid_run_report(), "")

    assert (run_dir / "diff.patch").read_text(encoding="utf-8") == ""
    assert '"completed": false' in (run_dir / "run.json").read_text(encoding="utf-8")


def test_save_run_artifacts_preserves_run_events(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    report = {
        "completed": True,
        "events": [
            {"schema_version": "event.v1", "event": "run_started", "timestamp": "2026-11-05T00:00:00+00:00"},
            {"schema_version": "event.v1", "event": "run_finished", "timestamp": "2026-11-05T00:00:01+00:00"},
        ],
    }
    report = _valid_run_report(**report, replay={"schema_version": "replay.v1"})

    _save_run_artifacts(run_dir, report, "diff")

    saved = (run_dir / "run.json").read_text(encoding="utf-8")
    assert '"event": "run_started"' in saved
    assert '"event": "run_finished"' in saved


def test_save_run_artifacts_writes_checkpoint_and_replay_reports(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"

    _save_run_artifacts(
        run_dir,
        _valid_run_report(completed=True, diff="diff"),
        "diff",
        checkpoint={"checkpoint_count": 3},
        replay={"mode": "events-only"},
    )

    assert '"checkpoint_count": 3' in (run_dir / "checkpoint.json").read_text(encoding="utf-8")
    assert '"mode": "events-only"' in (run_dir / "replay.json").read_text(encoding="utf-8")

    saved_report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert saved_report["schema_version"] == "run.v1"
    assert saved_report["diff"] == "diff"
    assert saved_report["replay"]["schema_version"] == "replay.v1"
    assert '"schema_version": "replay.v1"' in (run_dir / "replay.json").read_text(encoding="utf-8")


def test_save_run_artifacts_rejects_invalid_run_schema(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Invalid run.v1 artifact"):
        _save_run_artifacts(tmp_path / "run", {"completed": True}, "")


def test_save_run_artifacts_keeps_primary_report_if_diff_mirror_fails(tmp_path: Path, monkeypatch) -> None:
    original_write_text = Path.write_text

    def fail_diff_write(path: Path, *args, **kwargs):
        if path.name == "diff.patch":
            raise OSError("injected sidecar failure")
        return original_write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_diff_write)
    run_dir = tmp_path / "run"
    _save_run_artifacts(run_dir, _valid_run_report(diff="diff"), "diff")
    saved = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert saved["diff"] == "diff"
    assert "diff.patch: OSError: injected sidecar failure" in saved["artifact_mirror_errors"][0]
