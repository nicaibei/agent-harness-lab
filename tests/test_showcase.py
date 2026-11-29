"""Tests for the offline interview showcase flow."""

import subprocess

from evals import showcase


def test_showcase_reports_recorded_failure_scope_and_repair(monkeypatch, capsys) -> None:
    results = iter(
        [
            subprocess.CompletedProcess([], 1, "2 failed in 0.1s", ""),
            subprocess.CompletedProcess([], 0, "2 passed in 0.1s", ""),
        ]
    )
    monkeypatch.setattr(showcase, "_run_tests", lambda _workspace: next(results))

    assert showcase.replay_showcase() == 0

    output = capsys.readouterr().out
    assert "no model calls are made" in output
    assert "Historical Recovery Middleware retries: 0" in output
    assert "[1/2] Pre-fix fixture (replayed): 2 failed" in output
    assert "[2/2] Repaired fixture (replayed): 2 passed" in output
    assert "policy_decision denied" in output
    assert "Scope: row.py only | task_success=true | cost unknown" in output
