"""Tests for Recovery Middleware failure classification and recovery limits."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from langchain_core.messages import ToolMessage
import pytest

from harness.recovery import RecoveryMiddleware, classify_failure


def _request(name: str = "flaky_tool") -> SimpleNamespace:
    return SimpleNamespace(tool_call={"id": "call-1", "name": name, "args": {}})


def test_classifies_transient_and_terminal_failures() -> None:
    assert classify_failure(TimeoutError("timed out")) == "transient"
    assert classify_failure(
        ToolMessage(content="Policy denied tool call", status="error", tool_call_id="call-1")
    ) == "policy"
    assert classify_failure(
        ToolMessage(
            content="Policy denied tool call: tool call budget exhausted.",
            status="error",
            tool_call_id="call-1",
        )
    ) == "budget"
    assert classify_failure(
        ToolMessage(
            content="Policy denied tool call: budget exhausted is not allowlisted.",
            status="error",
            tool_call_id="call-1",
        )
    ) == "policy"
    assert classify_failure(
        ToolMessage(content="bad arguments", status="error", tool_call_id="call-1")
    ) == "tool_error"
    assert classify_failure(
        ToolMessage(
            content='{"success": false, "exit_code": 1, "output": "1 failed"}',
            status="success",
            tool_call_id="call-1",
        )
    ) == "tool_error"
    assert classify_failure('{"success": false, "exit_code": 1}') == "tool_error"
    assert classify_failure('{"success": false, "exit_code": 124, "output": "tests timed out"}') == "transient"


@pytest.mark.parametrize("category", ["environment", "dependency_conflict"])
@pytest.mark.parametrize("as_message", [False, True])
@pytest.mark.parametrize("output", ["dependency unavailable", "policy denied: timeout"])
def test_structured_environment_failure_takes_priority_over_transient_text(
    category: str, as_message: bool, output: str,
) -> None:
    payload = json.dumps({"success": False, "failure_class": category, "output": output})
    result = ToolMessage(content=payload, tool_call_id="call-1") if as_message else payload
    assert classify_failure(result) == category


def test_does_not_retry_structured_environment_failure_with_transient_text() -> None:
    attempts = 0
    events: list[dict[str, Any]] = []

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        return ToolMessage(
            content=json.dumps({"success": False, "failure_class": "environment", "output": "dependency unavailable"}),
            tool_call_id="call-1",
        )

    RecoveryMiddleware(on_event=events.append).wrap_tool_call(_request(), handler)
    assert attempts == 1
    assert [(event["event"], event.get("category")) for event in events] == [
        ("recovery_failure", "environment"),
        ("recovery_terminal", "environment"),
    ]


def test_evaluator_failure_is_not_retried_on_output_keywords() -> None:
    events: list[dict[str, Any]] = []
    attempts = 0

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        return ToolMessage(
            content=json.dumps({"success": False, "failure_class": "evaluator", "output": "pytest unavailable"}),
            tool_call_id="call-1",
        )

    RecoveryMiddleware(on_event=events.append).wrap_tool_call(_request(), handler)
    assert attempts == 1
    assert [(event["event"], event.get("category")) for event in events] == [
        ("recovery_failure", "evaluator"),
        ("recovery_terminal", "evaluator"),
    ]


@pytest.mark.parametrize("as_message", [False, True])
@pytest.mark.parametrize("success,failure_class,expected", [
    (True, None, None),
    (False, "test", "tool_error"),
])
def test_structured_test_results_take_priority_over_output_keywords(
    as_message: bool, success: bool, failure_class: str | None, expected: str | None,
) -> None:
    payload = json.dumps({"success": success, "failure_class": failure_class, "output": "timeout and dependency unavailable"})
    value = ToolMessage(content=payload, tool_call_id="call-1") if as_message else payload
    assert classify_failure(value) == expected


def test_successful_structured_tool_result_is_not_retried() -> None:
    attempts = 0
    events: list[dict[str, Any]] = []

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        return ToolMessage(
            content=json.dumps({"success": True, "output": "timeout test passed"}),
            tool_call_id="call-1",
        )

    RecoveryMiddleware(on_event=events.append).wrap_tool_call(_request(), handler)
    assert attempts == 1
    assert [event["event"] for event in events] == ["recovery_success"]


def test_error_status_is_not_overridden_by_success_payload() -> None:
    result = ToolMessage(
        content=json.dumps({"success": True, "output": "timeout"}),
        status="error",
        tool_call_id="call-1",
    )
    assert classify_failure(result) == "tool_error"


def test_retries_transient_exception_once() -> None:
    attempts = 0
    events: list[dict[str, Any]] = []

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TimeoutError("temporary timeout")
        return ToolMessage(content="ok", status="success", tool_call_id="call-1")

    result = RecoveryMiddleware(on_event=events.append).wrap_tool_call(_request(), handler)

    assert isinstance(result, ToolMessage)
    assert result.content == "ok"
    assert attempts == 2
    assert [event["event"] for event in events] == [
        "recovery_failure",
        "recovery_retry",
        "recovery_success",
    ]


def test_does_not_retry_policy_denial() -> None:
    attempts = 0

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        return ToolMessage(content="Policy denied tool call", status="error", tool_call_id="call-1")

    result = RecoveryMiddleware().wrap_tool_call(_request(), handler)

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert attempts == 1


def test_blocks_third_identical_call() -> None:
    attempts = 0

    def handler(_request: Any) -> ToolMessage:
        nonlocal attempts
        attempts += 1
        return ToolMessage(content="bad arguments", status="error", tool_call_id="call-1")

    recovery = RecoveryMiddleware(max_repeated_calls=2)
    recovery.wrap_tool_call(_request(), handler)
    recovery.wrap_tool_call(_request(), handler)
    result = recovery.wrap_tool_call(_request(), handler)

    assert isinstance(result, ToolMessage)
    assert "repeated identical" in str(result.content)
    assert attempts == 2
