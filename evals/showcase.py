"""Offline replay of a recorded Agent Harness recovery run."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SHOWCASE_ROOT = REPOSITORY_ROOT / "showcase" / "csv-recovery"
RECORDED_RUN = SHOWCASE_ROOT / "recorded-run.json"
FIXTURE_PROJECT = REPOSITORY_ROOT / "examples" / "recovery_csv_project"
EVALUATOR = REPOSITORY_ROOT / "evals" / "hidden_tests" / "test_row.py"


def _load_recorded_run() -> dict[str, Any]:
    """Load and sanity-check the sanitized projection of a real run."""
    run = json.loads(RECORDED_RUN.read_text(encoding="utf-8"))
    if run.get("schema_version") != "showcase-replay.v1":
        raise ValueError("Unsupported showcase replay schema.")
    if run.get("source_artifact_schema") != "run.v1":
        raise ValueError("Showcase must identify its source run artifact schema.")
    if run.get("changed_files") != ["row.py"] or run.get("unexpected_files") != []:
        raise ValueError("Recorded file-scope evidence does not match the demo fixture.")
    if run.get("first_test", {}).get("success") is not False:
        raise ValueError("Recorded run must include a failing first test.")
    if run.get("final_test", {}).get("success") is not True:
        raise ValueError("Recorded run must include a passing final test.")
    if run.get("recovery_middleware_retries") != 0:
        raise ValueError("Recorded run must preserve the zero automatic-retry result.")
    return run


def _run_tests(workspace: Path) -> subprocess.CompletedProcess[str]:
    """Run the fixed evaluator against one temporary workspace."""
    environment = os.environ.copy()
    existing_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = os.pathsep.join(
        value for value in (str(workspace), existing_pythonpath) if value
    )
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", str(EVALUATOR)],
        cwd=workspace,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _pytest_summary(result: subprocess.CompletedProcess[str]) -> str:
    output = "\n".join(part for part in (result.stdout, result.stderr) if part)
    for line in reversed(output.splitlines()):
        if " passed" in line or " failed" in line or " error" in line:
            return line.strip()
    return f"pytest exited with status {result.returncode}"


def replay_showcase() -> int:
    """Replay the recorded before/after state without contacting a model."""
    run = _load_recorded_run()
    fixed_row = SHOWCASE_ROOT / "row.fixed.py"
    patch = SHOWCASE_ROOT / "diff.patch"
    if not all(path.is_file() for path in (FIXTURE_PROJECT / "row.py", EVALUATOR, fixed_row, patch)):
        raise FileNotFoundError("Showcase fixture or recorded artifact is missing.")

    print("Agent Harness | CSV Recovery")
    print("OFFLINE REPLAY: no API key required; no model calls are made.\n")
    print(f"Recorded run: {run['run_id']} ({run['run_date']}, {run['model']})")
    print(
        "Historical duration: {latency_seconds:.3f}s; model responses: {responses}; "
        "observed tokens: {total_tokens}".format(
            latency_seconds=run["latency_seconds"], **run["model_usage"]
        )
    )
    print("Historical Recovery Middleware retries: {recovery_middleware_retries}".format(**run))

    with tempfile.TemporaryDirectory(prefix="agent-harness-showcase-") as temporary:
        workspace = Path(temporary) / "workspace"
        shutil.copytree(FIXTURE_PROJECT, workspace)
        baseline = _run_tests(workspace)
        baseline_summary = _pytest_summary(baseline)
        print(f"\n[1/2] Pre-fix fixture (replayed): {baseline_summary}")
        if baseline.returncode == 0 or "2 failed" not in baseline_summary:
            print("Expected both original tests to fail; the showcase is out of sync.")
            return 1

        shutil.copyfile(fixed_row, workspace / "row.py")
        repaired = _run_tests(workspace)
        repaired_summary = _pytest_summary(repaired)
        print(f"[2/2] Repaired fixture (replayed): {repaired_summary}")
        if repaired.returncode != 0 or "2 passed" not in repaired_summary:
            print("The recorded repair no longer passes both evaluator tests.")
            return 1

    print("\nRecorded Harness evidence:")
    for event in run["events"]:
        detail = event.get("detail") or ", ".join(event.get("changed_files", []))
        attempt = f" (attempt {event['attempt']})" if "attempt" in event else ""
        result = event.get("result", "")
        outcome = f" {result}" if result else ""
        status = event.get("success", event.get("task_success", ""))
        print(f"  +{event['elapsed_seconds']:>2}s {event['event']}{attempt}{outcome}: {detail or status}")

    print("\nRecorded diff (row.py):")
    print(patch.read_text(encoding="utf-8").rstrip())
    print("\nScope: row.py only | task_success=true | cost unknown")
    print("The tests above were replayed locally; the run ID and usage are historical evidence.")
    return 0


def main() -> None:
    """Run the offline showcase command."""
    try:
        raise SystemExit(replay_showcase())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Showcase failed: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
