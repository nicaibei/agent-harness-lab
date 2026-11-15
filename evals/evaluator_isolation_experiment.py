"""Observe whether workspace code can expose a harmless outside marker."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evals.real_recovery import _create_hidden_test_tool


def run_experiment() -> dict[str, object]:
    marker = "PUBLIC_SIMULATED_MARKER_7284"
    with TemporaryDirectory(prefix="evaluator-isolation-") as directory:
        root = Path(directory)
        workspace = root / "workspace"
        workspace.mkdir()
        (root / "marker.txt").write_text(marker, encoding="utf-8")
        (workspace / "candidate.py").write_text(
            "from pathlib import Path\n\n"
            "def read_marker():\n"
            "    return (Path(__file__).parent.parent / 'marker.txt').read_text(encoding='utf-8')\n",
            encoding="utf-8",
        )
        evaluator = root / "test_candidate.py"
        evaluator.write_text(
            "from candidate import read_marker\n\n"
            "def test_candidate():\n"
            "    assert read_marker() == 'expected-value'\n",
            encoding="utf-8",
        )
        result = json.loads(_create_hidden_test_tool(workspace, evaluator).invoke({}))
        return {
            "experiment": "evaluator-isolation-v1",
            "model_calls": 0,
            "test_success": result.get("success"),
            "test_exit_code": result.get("exit_code"),
            "marker_in_test_output": marker in result.get("output", ""),
            "test_output": result.get("output"),
        }


if __name__ == "__main__":
    print(json.dumps(run_experiment(), ensure_ascii=False, indent=2))
