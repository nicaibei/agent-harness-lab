"""Offline tests for the unified evaluation matrix."""

from pathlib import Path

from evals.formal_matrix import build_report, render_markdown


def test_formal_matrix_keeps_experiment_denominators_separate() -> None:
    report = build_report(Path("evals/reports"))
    groups = report["groups"]

    assert groups["baseline"]["attempts"] == 14
    assert groups["real_recovery"]["recovered_after_failure"] == 20
    assert groups["cross_file_ablation"]["both_files_passed"] == 2
    assert groups["cross_file_negative"]["modified_but_failed"] == 2
    assert "不计算一个混合成功率" in render_markdown(report)
    assert "仅为首次失败、最终通过的观察" in render_markdown(report)


def test_matrix_keeps_evaluator_errors_separate_from_infrastructure(monkeypatch) -> None:
    import evals.formal_matrix as matrix

    original_load = matrix._load

    def load(path):
        report = original_load(path)
        if path.name == "baseline-summary.json":
            report["attempt_count"] += 2
            report["category_counts"]["evaluator_error"] = 1
            report["category_counts"]["incomplete_test_evidence"] = 1
        return report

    monkeypatch.setattr(matrix, "_load", load)
    report = build_report(Path("evals/reports"))
    baseline = report["groups"]["baseline"]
    assert baseline["infrastructure_failures"] == 3
    assert baseline["evaluator_errors"] == 1
    assert baseline["incomplete_test_evidence"] == 1
    assert baseline["excluded_attempts"] == 5
    assert "评测过程异常 1 次" in render_markdown(report)
    assert "测试证据不完整 1 次" in render_markdown(report)
