"""Capture bounded, non-secret provenance for a new run."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path, PurePosixPath


def _git_output(root: Path, *args: str) -> str | None:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=root, stderr=subprocess.DEVNULL, timeout=5,
        ).decode("utf-8", errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _git_bytes(root: Path, *args: str) -> bytes | None:
    try:
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None


def _untracked_manifest(root: Path) -> tuple[int | None, str | None]:
    paths = _git_bytes(root, "ls-files", "--others", "--exclude-standard", "-z")
    if paths is None:
        return None, None
    manifest: dict[str, str] = {}
    try:
        for raw_path in paths.split(b"\0"):
            if not raw_path:
                continue
            relative = os.fsdecode(raw_path)
            if Path(relative).is_absolute() or ".." in PurePosixPath(relative.replace("\\", "/")).parts:
                return None, None
            path = root / Path(relative)
            content = os.readlink(path).encode("utf-8") if path.is_symlink() else path.read_bytes()
            manifest[relative.replace("\\", "/")] = hashlib.sha256(content).hexdigest()
    except OSError:
        return None, None
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return len(manifest), hashlib.sha256(encoded).hexdigest()


def capture_reproducibility(
    root: Path, *, task_id: str | None, issue: str, initial_files: Mapping[str, str] | None,
    model: str, test_argv: list[str], workspace: Path, evaluator: Path | None = None,
) -> dict[str, object]:
    """Record observed identities; unavailable or provider-controlled values stay unknown."""
    revision = _git_output(root, "rev-parse", "--verify", "HEAD")
    status = _git_output(root, "status", "--porcelain", "--untracked-files=normal")
    tracked_diff = _git_bytes(root, "diff", "--binary", "HEAD")
    untracked_count, untracked_hash = _untracked_manifest(root)
    file_manifest = (
        json.dumps(dict(initial_files), ensure_ascii=False, sort_keys=True,
                   separators=(",", ":")).encode("utf-8")
        if initial_files is not None else None
    )
    try:
        evaluator_hash = hashlib.sha256(evaluator.read_bytes()).hexdigest() if evaluator else None
    except OSError:
        evaluator_hash = None
    return {
        "schema_version": "reproducibility.v1",
        "source": {
            "git_commit": revision,
            "worktree_dirty": None if status is None else bool(status),
            "tracked_diff_sha256": hashlib.sha256(tracked_diff).hexdigest() if tracked_diff is not None else None,
            "untracked_file_count": untracked_count,
            "untracked_manifest_sha256": untracked_hash,
        },
        "task": {
            "task_id": task_id,
            "issue_sha256": hashlib.sha256(issue.encode("utf-8")).hexdigest(),
            "initial_workspace_sha256": hashlib.sha256(file_manifest).hexdigest() if file_manifest else None,
            "evaluator_sha256": evaluator_hash,
        },
        "model": {"name": model, "provider_model_version": None, "sampling_parameters": None},
        "test_command": {"argv": test_argv, "cwd": str(workspace), "timeout_seconds": 120},
        "python_version": sys.version.split()[0],
    }
