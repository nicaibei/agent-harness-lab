"""Offline checks for reproducibility metadata and missing source information."""

import subprocess
from pathlib import Path

from harness.reproducibility import capture_reproducibility


def test_metadata_tracks_task_content_and_preserves_unknown_source(tmp_path: Path, monkeypatch) -> None:
    def unavailable(*args, **kwargs):
        raise FileNotFoundError("git unavailable")

    monkeypatch.setattr(subprocess, "check_output", unavailable)
    evaluator = tmp_path / "evaluator.py"
    evaluator.write_text("version 1", encoding="utf-8")
    kwargs = {"task_id": "task", "issue": "fix", "initial_files": {"a.py": "hash"},
              "model": "example", "test_argv": ["python", "-m", "pytest"],
              "workspace": tmp_path, "evaluator": evaluator}
    first = capture_reproducibility(tmp_path, **kwargs)
    evaluator.write_text("version 2", encoding="utf-8")
    second = capture_reproducibility(tmp_path, **kwargs)
    assert first["source"]["git_commit"] is None
    assert first["source"]["worktree_dirty"] is None
    assert first["source"]["tracked_diff_sha256"] is None
    assert first["source"]["untracked_manifest_sha256"] is None
    assert first["task"]["evaluator_sha256"] != second["task"]["evaluator_sha256"]
    assert first["task"]["initial_workspace_sha256"] == second["task"]["initial_workspace_sha256"]
    kwargs["initial_files"] = {"a.py": "another-hash"}
    third = capture_reproducibility(tmp_path, **kwargs)
    assert first["task"]["initial_workspace_sha256"] != third["task"]["initial_workspace_sha256"]
    assert first["model"]["provider_model_version"] is None


def test_metadata_hashes_tracked_diff_and_untracked_file_contents(tmp_path: Path, monkeypatch) -> None:
    untracked = tmp_path / "new.py"
    untracked.write_text("before", encoding="utf-8")

    def git_output(command, **kwargs):
        if command[1:4] == ["rev-parse", "--verify", "HEAD"]:
            return b"abc123\n"
        if command[1:3] == ["status", "--porcelain"]:
            return b" M tracked.py\0?? new.py\0"
        if command[1:4] == ["diff", "--binary", "HEAD"]:
            return b"tracked patch"
        if command[1:5] == ["ls-files", "--others", "--exclude-standard", "-z"]:
            return b"new.py\0"
        raise AssertionError(command)

    monkeypatch.setattr(subprocess, "check_output", git_output)
    kwargs = {"task_id": "task", "issue": "fix", "initial_files": {}, "model": "example",
              "test_argv": ["python", "-m", "pytest"], "workspace": tmp_path}
    first = capture_reproducibility(tmp_path, **kwargs)
    untracked.write_text("after", encoding="utf-8")
    second = capture_reproducibility(tmp_path, **kwargs)
    assert first["source"]["git_commit"] == "abc123"
    assert first["source"]["tracked_diff_sha256"] == second["source"]["tracked_diff_sha256"]
    assert first["source"]["untracked_file_count"] == 1
    assert first["source"]["untracked_manifest_sha256"] != second["source"]["untracked_manifest_sha256"]
