"""Integration tests for Recovery Middleware in a Deep Agents graph."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import json

import pytest
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from harness.policy import PolicyMiddleware
from harness.recovery import RecoveryMiddleware


class BoundFakeChatModel(FakeMessagesListChatModel):
    """Offline fake model that accepts the tool binding used by create_deep_agent."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> BoundFakeChatModel:
        return self


def _make_flaky_tool(attempts: list[int]) -> Any:
    @tool
    def flaky_tool(value: str) -> str:
        """Fail once with a transient timeout, then return a result."""
        attempts.append(1)
        if len(attempts) == 1:
            raise TimeoutError("temporary timeout")
        return f"ok:{value}"

    return flaky_tool


def test_agent_graph_retries_transient_tool_failure() -> None:
    attempts: list[int] = []
    events: list[dict[str, Any]] = []
    flaky_tool = _make_flaky_tool(attempts)

    with TemporaryDirectory() as directory:
        agent = create_deep_agent(
            model=BoundFakeChatModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"name": "flaky_tool", "args": {"value": "x"}, "id": "flaky-call"}
                        ],
                    ),
                    AIMessage(content="finished"),
                ]
            ),
            backend=FilesystemBackend(root_dir=Path(directory), virtual_mode=True),
            tools=[flaky_tool],
            middleware=[RecoveryMiddleware(on_event=events.append)],
        )
        result = agent.invoke({"messages": [("user", "run the flaky tool")]})

    tool_results = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert len(tool_results) == 1
    assert tool_results[0].status == "success"
    assert tool_results[0].content == "ok:x"
    assert len(attempts) == 2
    assert [event["event"] for event in events] == [
        "recovery_failure",
        "recovery_retry",
        "recovery_success",
    ]


def test_agent_graph_classifies_policy_budget_denial_as_budget() -> None:
    events: list[dict[str, Any]] = []
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "safe.txt").write_text("safe", encoding="utf-8")
        agent = create_deep_agent(
            model=BoundFakeChatModel(
                responses=[
                    AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"file_path": "/safe.txt"}, "id": "first"}]),
                    AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"file_path": "/safe.txt"}, "id": "second"}]),
                    AIMessage(content="finished"),
                ]
            ),
            backend=FilesystemBackend(root_dir=root, virtual_mode=True),
            middleware=[RecoveryMiddleware(on_event=events.append), PolicyMiddleware(max_tool_calls=1)],
        )
        result = agent.invoke({"messages": [("user", "read the file twice")]})

    messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert len(messages) == 2
    assert messages[1].status == "error"
    assert "budget exhausted" in str(messages[1].content)
    assert [(event["event"], event.get("category")) for event in events] == [
        ("recovery_success", None),
        ("recovery_failure", "budget"),
        ("recovery_terminal", "budget"),
    ]


def test_agent_graph_can_correct_tool_arguments_after_terminal_error() -> None:
    events: list[dict[str, Any]] = []

    @tool
    def validate_value(value: str) -> str:
        """Accept only the corrected value."""
        if value != "correct":
            raise ValueError("value must be 'correct'")
        return "validated"

    with TemporaryDirectory() as directory:
        agent = create_deep_agent(
            model=BoundFakeChatModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"name": "validate_value", "args": {"value": "wrong"}, "id": "bad-call"}
                        ],
                    ),
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"name": "validate_value", "args": {"value": "correct"}, "id": "fixed-call"}
                        ],
                    ),
                    AIMessage(content="finished"),
                ]
            ),
            backend=FilesystemBackend(root_dir=Path(directory), virtual_mode=True),
            tools=[validate_value],
            middleware=[RecoveryMiddleware(on_event=events.append)],
        )
        result = agent.invoke({"messages": [("user", "validate the value")]})

    tool_results = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert len(tool_results) == 2
    assert tool_results[0].status == "error"
    assert "value must be" in str(tool_results[0].content)
    assert tool_results[1].status == "success"
    assert tool_results[1].content == "validated"
    assert [event["event"] for event in events] == [
        "recovery_failure",
        "recovery_terminal",
        "recovery_success",
    ]


def test_agent_graph_can_recover_from_failed_test_result() -> None:
    events: list[dict[str, Any]] = []

    @tool
    def injected_tests(fix: bool = False) -> str:
        """Return a failed test result until the model requests a fix."""
        if not fix:
            return json.dumps({"success": False, "exit_code": 1, "output": "1 failed: expected 2"})
        return json.dumps({"success": True, "exit_code": 0, "output": "1 passed"})

    with TemporaryDirectory() as directory:
        agent = create_deep_agent(
            model=BoundFakeChatModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"name": "injected_tests", "args": {"fix": False}, "id": "failed-tests"}
                        ],
                    ),
                    AIMessage(
                        content="",
                        tool_calls=[
                            {"name": "injected_tests", "args": {"fix": True}, "id": "fixed-tests"}
                        ],
                    ),
                    AIMessage(content="finished"),
                ]
            ),
            backend=FilesystemBackend(root_dir=Path(directory), virtual_mode=True),
            tools=[injected_tests],
            middleware=[RecoveryMiddleware(on_event=events.append)],
        )
        result = agent.invoke({"messages": [("user", "run the tests")]})

    tool_results = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert len(tool_results) == 2
    assert json.loads(tool_results[0].content)["success"] is False
    assert json.loads(tool_results[1].content)["success"] is True
    assert [event["event"] for event in events] == [
        "recovery_failure",
        "recovery_terminal",
        "recovery_success",
    ]


def test_agent_graph_does_not_retry_test_output_keywords() -> None:
    events: list[dict[str, Any]] = []
    calls: list[bool] = []

    @tool
    def tests_with_timeout_in_output(fix: bool) -> str:
        """Report the status of a test with a timeout in its name."""
        calls.append(fix)
        return json.dumps({
            "success": fix,
            "failure_class": None if fix else "test",
            "output": "timeout test passed" if fix else "timeout test failed",
        })

    with TemporaryDirectory() as directory:
        agent = create_deep_agent(
            model=BoundFakeChatModel(responses=[
                AIMessage(content="", tool_calls=[{"name": "tests_with_timeout_in_output", "args": {"fix": False}, "id": "failed"}]),
                AIMessage(content="", tool_calls=[{"name": "tests_with_timeout_in_output", "args": {"fix": True}, "id": "passed"}]),
                AIMessage(content="finished"),
            ]),
            backend=FilesystemBackend(root_dir=Path(directory), virtual_mode=True),
            tools=[tests_with_timeout_in_output],
            middleware=[RecoveryMiddleware(on_event=events.append)],
        )
        agent.invoke({"messages": [("user", "run the tests")]})

    assert calls == [False, True]
    assert [(event["event"], event.get("category")) for event in events] == [
        ("recovery_failure", "tool_error"),
        ("recovery_terminal", "tool_error"),
        ("recovery_success", None),
    ]


@pytest.mark.parametrize("runner", ["baseline", "recovery"])
@pytest.mark.parametrize("budget,allow_tool,expected_calls", [(1, True, 1), (2, True, 2), (2, False, 0)])
@pytest.mark.parametrize("raises_timeout", [False, True])
def test_runner_policy_budget_applies_to_every_automatic_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runner: str, budget: int,
    allow_tool: bool, expected_calls: int, raises_timeout: bool,
) -> None:
    from agent_app import baseline
    from evals import real_recovery

    module = baseline if runner == "baseline" else real_recovery
    calls: list[int] = []

    @tool
    def run_tests() -> str:
        """Return a temporary failure before succeeding."""
        calls.append(1)
        if len(calls) == 1:
            if raises_timeout:
                raise TimeoutError("temporary timeout")
            return json.dumps({"success": False, "output": "temporary timeout"})
        return json.dumps({"success": True, "output": "passed"})

    monkeypatch.setattr(module, "load_dotenv", lambda *args: None)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-placeholder")
    monkeypatch.setenv("DEEPSEEK_MODEL", "fake-offline")
    monkeypatch.setattr(module, "RUNS_ROOT" if runner == "baseline" else "RECOVERY_RUNS_ROOT", tmp_path)
    monkeypatch.setattr(module, "_create_test_tool" if runner == "baseline" else "_create_hidden_test_tool",
                        lambda *args, **kwargs: run_tests)
    monkeypatch.setattr(module, "PolicyMiddleware", lambda **kwargs: PolicyMiddleware(
        **{**kwargs, "max_tool_calls": budget,
           "allowed_tools": frozenset({"run_tests"}) if allow_tool else frozenset()},
    ))
    responses = [
        AIMessage(content="", tool_calls=[{"name": "run_tests", "args": {}, "id": "test"}]),
        AIMessage(content="finished"),
    ]
    monkeypatch.setattr(module, "ChatOpenAI", lambda **kwargs: BoundFakeChatModel(responses=responses))
    run_dir = (baseline.run_task("offline", baseline.DEFAULT_PROJECT, task_id="calculator-add-floats")
               if runner == "baseline" else real_recovery.run_recovery_task("csv-row"))
    report = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    decisions = [event for event in report["events"] if event["event"] == "policy_decision"]
    assert len(calls) == expected_calls
    expected_decisions = ["deny"] if not allow_tool else (["allow", "deny"] if budget == 1 else ["allow", "allow"])
    assert [event["decision"] for event in decisions] == expected_decisions
    if not allow_tool:
        assert any(event.get("category") == "policy" for event in report["events"])
        assert not any(event["event"] == "recovery_retry" for event in report["events"])
    elif budget == 1:
        assert "budget exhausted" in report["test_runs"][-1]
        assert any(event.get("category") == "budget" for event in report["events"])
