"""Exercise persisted usage and file evidence through real offline Agent graphs."""

import json
import hashlib
from pathlib import Path

import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatResult

from agent_app import baseline
from evals import real_recovery
from evals.formal_runner import run_model_task
from tests.test_real_recovery import BoundFakeChatModel


class FailingSecondResponseModel(BoundFakeChatModel):
    """Raise after one observed response to exercise runner exception handling."""

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: object,
    ) -> ChatResult:
        if self.i == 1:
            msg = "Injected offline model failure"
            raise RuntimeError(msg)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def _tool_message(name: str, args: dict[str, object], call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}],
                     usage_metadata={"input_tokens": 3, "output_tokens": 2, "total_tokens": 5})


def _offline_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(baseline, "load_dotenv", lambda *args: None)
    monkeypatch.setattr(real_recovery, "load_dotenv", lambda *args: None)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-placeholder")
    monkeypatch.setenv("DEEPSEEK_MODEL", "fake-offline")


def test_formal_recovery_persists_partial_usage_and_automatic_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline_settings(monkeypatch)
    monkeypatch.setattr(real_recovery, "RECOVERY_RUNS_ROOT", tmp_path)
    fixed = ('def parse_row(value: str) -> dict[str, int | str]:\n'
             '    name, score = value.split(",")\n'
             '    return {"name": name.strip(), "score": int(score)}\n')
    responses = [
        _tool_message("run_tests", {}, "first"),
        _tool_message("write_file", {"file_path": "/row.py", "content": fixed}, "fix"),
        _tool_message("run_tests", {}, "second"),
        AIMessage(content="finished"),
    ]
    monkeypatch.setattr(real_recovery, "ChatOpenAI", lambda **kwargs: BoundFakeChatModel(responses=responses))
    result = run_model_task("real-recovery-csv-row")
    report = json.loads(Path(result["run_artifact"]).read_text(encoding="utf-8"))
    metadata = report["reproducibility"]
    assert metadata["task"]["issue_sha256"]
    assert metadata["task"]["initial_workspace_sha256"]
    assert metadata["task"]["evaluator_sha256"]
    assert metadata["task"]["evaluator_sha256"] == hashlib.sha256(
        Path(report["hidden_evaluator"]).read_bytes()
    ).hexdigest()
    assert metadata["test_command"]["argv"][1:4] == ["-m", "pytest", "-q"]
    assert metadata["test_command"]["argv"][-1] == report["hidden_evaluator"]
    assert metadata["model"]["name"] == "fake-offline"
    assert metadata["model"]["sampling_parameters"] is None
    assert metadata["source"]["worktree_dirty"] in (True, False, None)
    assert "offline-placeholder" not in json.dumps(metadata)
    assert result["task_success"] is True
    assert result["first_test_failed"] is True
    assert result["changed_files"] == ["row.py"]
    assert result["unexpected_files"] == []
    assert result["model_usage"] == report["model_usage"]
    assert result["model_usage"]["model_invocations"] == 4
    assert result["model_usage"]["responses_with_usage"] == 3
    assert result["model_usage"]["token_usage_status"] == "partial"
    assert result["model_usage"]["observed_tokens"]["total_tokens"] == 15
    assert result["cost"] is None


def test_baseline_uses_callback_collector_and_persists_hashes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline_settings(monkeypatch)
    monkeypatch.setattr(baseline, "RUNS_ROOT", tmp_path)
    original = (baseline.DEFAULT_PROJECT / "calculator.py").read_text(encoding="utf-8")
    responses = [
        _tool_message("write_file", {"file_path": "/calculator.py", "content": original +
            "\n\ndef multiply(left: float, right: float) -> float:\n    return left * right\n"}, "multiply"),
        _tool_message("run_tests", {}, "verify"),
        AIMessage(content="finished"),
    ]
    monkeypatch.setattr(baseline, "ChatOpenAI", lambda **kwargs: BoundFakeChatModel(responses=responses))
    result = run_model_task("calculator-multiply")
    report = json.loads(Path(result["run_artifact"]).read_text(encoding="utf-8"))
    metadata = report["reproducibility"]
    assert metadata["task"]["initial_workspace_sha256"]
    assert metadata["task"]["evaluator_sha256"] is None
    assert metadata["test_command"]["argv"][1:] == ["-m", "pytest", "-q"]
    assert metadata["test_command"]["cwd"] == report["workspace"]
    assert result["task_success"] is True
    assert result["changed_files"] == ["calculator.py"]
    assert report["file_changes"]["before"]["calculator.py"] != report["file_changes"]["after"]["calculator.py"]
    assert result["model_usage"]["model_responses"] == 3
    assert result["model_usage"]["token_usage_status"] == "partial"
    assert result["model_usage"]["observed_tokens"]["total_tokens"] == 10


def test_baseline_issue_run_generates_task_id_and_saves_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    _offline_settings(monkeypatch)
    monkeypatch.setattr(baseline, "RUNS_ROOT", tmp_path)
    monkeypatch.setattr(baseline, "ChatOpenAI", lambda **kwargs: object())
    monkeypatch.setattr(baseline, "create_deep_agent", lambda **kwargs: SimpleNamespace(
        invoke=lambda *args, **kwargs: {"messages": []},
    ))

    issue = "Fix parsing for free-form issue runs."
    run_dir = baseline.run_task(issue, baseline.DEFAULT_PROJECT)
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    expected_task_id = f"issue-{hashlib.sha256(issue.encode('utf-8')).hexdigest()[:12]}"

    assert report["task_id"] == expected_task_id
    assert report["schema_version"] == "run.v1"


def test_runner_retains_prior_usage_after_later_model_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _offline_settings(monkeypatch)
    monkeypatch.setattr(real_recovery, "RECOVERY_RUNS_ROOT", tmp_path)
    responses = [_tool_message("run_tests", {}, "first"), AIMessage(content="unreachable")]
    monkeypatch.setattr(real_recovery, "ChatOpenAI", lambda **kwargs: FailingSecondResponseModel(responses=responses))
    result = run_model_task("real-recovery-csv-row")
    report = json.loads(Path(result["run_artifact"]).read_text(encoding="utf-8"))
    assert result["task_success"] is False
    assert report["completed"] is False
    assert "Injected offline model failure" in report["execution_error"]
    assert report["model_usage"]["model_invocations"] == 2
    assert report["model_usage"]["model_errors"] == 1
    assert report["model_usage"]["token_usage_status"] == "partial"
    assert report["model_usage"]["observed_tokens"]["total_tokens"] == 5


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
@pytest.mark.parametrize("bad_result", ["not-json", "[]", '{"success": "true"}'])
def test_runner_saves_incomplete_test_history_without_stale_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str, bad_result: str,
) -> None:
    from types import SimpleNamespace

    _offline_settings(monkeypatch)
    module = baseline if runner == "baseline" else real_recovery
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)
    messages = [
        ToolMessage(content=value, name="run_tests", tool_call_id=str(index))
        for index, value in enumerate(['{"success": false}', '{"success": true}', bad_result])
    ]
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: object())
    monkeypatch.setattr(module, "create_deep_agent", lambda **kwargs: SimpleNamespace(
        invoke=lambda *args, **kwargs: {"messages": messages},
    ))
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert report["test_runs"] == [message.content for message in messages]
    assert report["tests_passed"] is False
    assert report["test_evidence_status"] == "incomplete"
    if runner == "recovery":
        assert report["outcome"] == "evaluation_incomplete"
    assert (run_dir / "diff.patch").is_file()


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
def test_runner_saves_artifact_when_agent_graph_initialization_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str,
) -> None:
    _offline_settings(monkeypatch)
    module = baseline if runner == "baseline" else real_recovery
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: object())

    def fail_initialization(**kwargs):
        raise RuntimeError("injected graph initialization failure")

    monkeypatch.setattr(module, "create_deep_agent", fail_initialization)
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert report["completed"] is False
    assert "injected graph initialization failure" in report["execution_error"]
    assert any(event["event"] == "agent_error" for event in report["events"])
    assert report["events"][-1]["event"] == "run_finished"
    assert report["schema_version"] == "run.v1"


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
def test_runner_preserves_partial_artifact_when_text_snapshot_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str,
) -> None:
    from types import SimpleNamespace

    _offline_settings(monkeypatch)
    module = baseline if runner == "baseline" else real_recovery
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)
    original_snapshot = baseline._snapshot_files
    calls = 0

    def fail_after_snapshot(root: Path):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("injected final text snapshot failure")
        return original_snapshot(root)

    monkeypatch.setattr(baseline, "_snapshot_files", fail_after_snapshot)
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: object())
    monkeypatch.setattr(module, "create_deep_agent", lambda **kwargs: SimpleNamespace(
        invoke=lambda *args, **kwargs: {"messages": []},
    ))
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert report["workspace_snapshot_status"]["after_text"] == "unavailable"
    assert report["workspace_snapshot_status"]["after_hashes"] == "complete"
    assert report["workspace_snapshot_status"]["diff"] == "unavailable"
    assert any(event["event"] == "workspace_snapshot_error" for event in report["events"])
    if runner == "recovery":
        assert report["outcome"] == "evaluation_incomplete"


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
def test_runner_saves_report_when_workspace_copy_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str,
) -> None:
    _offline_settings(monkeypatch)
    module = baseline if runner == "baseline" else real_recovery
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)

    def fail_copy(*args, **kwargs):
        raise OSError("injected workspace copy failure")

    monkeypatch.setattr(module.shutil, "copytree", fail_copy)
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: object())
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert report["completed"] is False
    assert "workspace copy failure" in report["execution_error"]
    assert report["workspace_snapshot_status"]["before_hashes"] == "unavailable"
    assert report["test_evidence_status"] == "incomplete"
    assert (run_dir / "diff.patch").is_file()


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
def test_checkpoint_summary_failure_does_not_prevent_primary_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str,
) -> None:
    from types import SimpleNamespace

    _offline_settings(monkeypatch)
    module = baseline if runner == "baseline" else real_recovery
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: object())
    monkeypatch.setattr(module, "create_deep_agent", lambda **kwargs: SimpleNamespace(
        invoke=lambda *args, **kwargs: {"messages": []},
    ))
    monkeypatch.setattr(module, "summarize_checkpoints", lambda *args: (_ for _ in ()).throw(
        OSError("injected checkpoint read failure")
    ))
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert report["checkpoint"]["status"] == "unavailable"
    assert any(event["event"] == "checkpoint_summary_error" for event in report["events"])
