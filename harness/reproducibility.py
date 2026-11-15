"""Capture bounded, non-secret provenance for a new run."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path


def _git_output(root: Path, *args: str) -> str | None:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=root, stderr=subprocess.DEVNULL, timeout=5,
        ).decode("utf-8", errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None


def capture_reproducibility(
    root: Path, *, task_id: str | None, issue: str, initial_files: Mapping[str, str],
    model: str, test_argv: list[str], workspace: Path, evaluator: Path | None = None,
) -> dict[str, object]:
    """Record observed identities; unavailable or provider-controlled values stay unknown."""
    revision = _git_output(root, "rev-parse", "--verify", "HEAD")
    status = _git_output(root, "status", "--porcelain", "--untracked-files=normal")
    file_manifest = json.dumps(dict(initial_files), ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")).encode("utf-8")
    try:
        evaluator_hash = hashlib.sha256(evaluator.read_bytes()).hexdigest() if evaluator else None
    except OSError:
        evaluator_hash = None
    return {
        "schema_version": "reproducibility.v1",
        "source": {"git_commit": revision, "worktree_dirty": None if status is None else bool(status)},
        "task": {
            "task_id": task_id,
            "issue_sha256": hashlib.sha256(issue.encode("utf-8")).hexdigest(),
            "initial_workspace_sha256": hashlib.sha256(file_manifest).hexdigest(),
            "evaluator_sha256": evaluator_hash,
        },
        "model": {"name": model, "provider_model_version": None, "sampling_parameters": None},
        "test_command": {"argv": test_argv, "cwd": str(workspace), "timeout_seconds": 120},
        "python_version": sys.version.split()[0],
    }
