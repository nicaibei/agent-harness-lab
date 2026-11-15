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
    assert first["source"] == {"git_commit": None, "worktree_dirty": None}
    assert first["task"]["evaluator_sha256"] != second["task"]["evaluator_sha256"]
    assert first["task"]["initial_workspace_sha256"] == second["task"]["initial_workspace_sha256"]
    kwargs["initial_files"] = {"a.py": "another-hash"}
    third = capture_reproducibility(tmp_path, **kwargs)
    assert first["task"]["initial_workspace_sha256"] != third["task"]["initial_workspace_sha256"]
    assert first["model"]["provider_model_version"] is None
