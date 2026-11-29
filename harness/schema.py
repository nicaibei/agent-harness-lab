"""Versioned run-artifact schema helpers."""

from __future__ import annotations

from collections.abc import Mapping


RUN_SCHEMA_VERSION = "run.v1"
EVENT_SCHEMA_VERSION = "event.v1"
REPLAY_SCHEMA_VERSION = "replay.v1"

_RUN_REQUIRED_FIELDS = {
    "schema_version", "run_id", "task_id", "scenario", "completed", "tests_passed",
    "execution_error", "test_runs", "diff", "events", "replay",
}


def validate_run_report(report: object) -> list[str]:
    """Return deterministic schema errors without mutating an artifact."""
    if not isinstance(report, Mapping):
        return ["run report must be an object"]
    errors: list[str] = []
    missing = sorted(_RUN_REQUIRED_FIELDS - set(report))
    if missing:
        errors.append(f"missing required fields: {', '.join(missing)}")
    if report.get("schema_version") != RUN_SCHEMA_VERSION:
        errors.append("schema_version must be 'run.v1'")
    for field in ("run_id", "task_id", "scenario"):
        if field in report and not isinstance(report[field], str):
            errors.append(f"{field} must be a string")
    for field in ("completed", "tests_passed"):
        if field in report and type(report[field]) is not bool:
            errors.append(f"{field} must be a boolean")
    if "execution_error" in report and report["execution_error"] is not None and not isinstance(report["execution_error"], str):
        errors.append("execution_error must be a string or null")
    if "test_runs" in report and not isinstance(report["test_runs"], list):
        errors.append("test_runs must be an array")
    elif isinstance(report.get("test_runs"), list) and not all(
        isinstance(value, str) for value in report["test_runs"]
    ):
        errors.append("test_runs entries must be strings")
    if "diff" in report and not isinstance(report["diff"], str):
        errors.append("diff must be a string")
    if "events" in report:
        if not isinstance(report["events"], list):
            errors.append("events must be an array")
        else:
            for index, event in enumerate(report["events"]):
                if not isinstance(event, Mapping):
                    errors.append(f"events[{index}] must be an object")
                elif (event.get("schema_version") != EVENT_SCHEMA_VERSION
                      or not isinstance(event.get("event"), str)
                      or not isinstance(event.get("timestamp"), str)):
                    errors.append(f"events[{index}] must contain a valid event.v1 envelope")
    replay = report.get("replay")
    if isinstance(replay, Mapping) and replay.get("schema_version") != REPLAY_SCHEMA_VERSION:
        errors.append("replay.schema_version must be 'replay.v1'")
    elif "replay" in report and not isinstance(replay, Mapping):
        errors.append("replay must be an object")
    return errors


def normalize_replay_report(replay: Mapping[str, object]) -> dict[str, object]:
    """Add the stable version field to a replay summary."""
    normalized = dict(replay)
    normalized.setdefault("schema_version", REPLAY_SCHEMA_VERSION)
    return normalized


def normalize_run_report(
    report: Mapping[str, object],
    diff: str,
    replay: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Add the stable envelope fields before writing a run artifact."""
    normalized = dict(report)
    normalized.setdefault("schema_version", RUN_SCHEMA_VERSION)
    normalized.setdefault("diff", diff)
    normalized.setdefault("execution_error", None)
    normalized.setdefault("test_runs", [])
    normalized.setdefault("events", [])
    if replay is not None:
        normalized["replay"] = normalize_replay_report(replay)
    return normalized
