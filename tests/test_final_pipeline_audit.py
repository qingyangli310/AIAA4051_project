from __future__ import annotations

import pytest

from scripts.analyze_final_pipeline_pairs import build_report, compare


def _row(a: bool, b: bool) -> dict:
    return {
        "branches": {
            "a": {"final_result": {"success": a}},
            "b": {"final_result": {"success": b}},
        }
    }


def test_paired_comparison_counts_and_exact_mcnemar():
    report = compare(
        [_row(True, True), _row(False, False), _row(True, False), _row(False, True)],
        "a",
        "b",
    )
    assert report["n_pairs"] == 4
    assert report["both_success"] == 1
    assert report["both_fail"] == 1
    assert report["a_success_b_failure"] == 1
    assert report["b_success_a_failure"] == 1
    assert report["a_success_rate"] == report["b_success_rate"] == 0.5
    assert report["mcnemar_exact_two_sided_p_unadjusted"] == 1.0
    assert report["mcnemar_applicable"] is True


def test_paired_comparison_marks_no_discordance_as_uninformative():
    report = compare([_row(True, True), _row(False, False)], "a", "b")
    assert report["discordant_pairs"] == 0
    assert report["mcnemar_exact_two_sided_p_unadjusted"] is None
    assert report["mcnemar_applicable"] is False


def test_paired_comparison_requires_boolean_outcomes():
    with pytest.raises(ValueError, match="must be booleans"):
        compare([_row(1, False)], "a", "b")


def test_formal_v4_data_audit_and_pair_report():
    report = build_report()
    assert report["audit"]["environment_isolation"]["test_disjoint_from_train_dev"]
    assert report["splits"]["id"]["n_pairs"] == 162
    assert report["splits"]["ood"]["n_pairs"] == 162
    assert report["splits"]["ood"]["shuffled_feedback_content_changed"] == 0
    assert report["splits"]["id"]["shuffled_feedback_content_changed"] == 125
    assert "not Direct Generation" in report["direct_condition_scope"]
