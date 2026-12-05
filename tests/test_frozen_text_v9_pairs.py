from __future__ import annotations

from scripts.analyze_frozen_text_v9_repair_v4_pairs import _paired_success, build_report


def test_exact_two_sided_mcnemar_counts_discordant_pairs():
    report = _paired_success([(True, True), (False, False), (True, False), (True, False), (False, True)])
    assert report["n_pairs"] == 5
    assert report["both_success"] == 1
    assert report["both_fail"] == 1
    assert report["v9_success_trace_failure"] == 2
    assert report["trace_success_v9_failure"] == 1
    assert report["mcnemar_exact_two_sided_p_unadjusted"] == 1.0


def test_v9_and_trace_frozen_runs_are_paired_and_audited():
    report = build_report()
    assert report["id_ood_pairing"] == {
        "id_base_sample_ids": 162,
        "ood_base_sample_ids": 162,
        "paired_count": 162,
        "sets_equal": True,
    }
    assert report["verifier_v9_inference_runtime"] == {
        "device": "CPU",
        "pytorch": "2.6.0",
        "transformers": "4.57.6",
        "evidence": "results/frozen_text_v9_repair_v4/README.md",
        "does_not_describe_training_hardware": True,
    }
    assert "assumes independent pairs" in report["mcnemar_applicability"]
    id_result = report["splits"]["id"]["text_verifier_v9_vs_trace_v1_fixed_repair_v4"]
    assert (id_result["v9_success_rate"], id_result["trace_success_rate"]) == (83 / 162, 48 / 162)
    assert (id_result["both_success"], id_result["both_fail"]) == (42, 73)
    assert (id_result["v9_success_trace_failure"], id_result["trace_success_v9_failure"]) == (41, 6)
    assert id_result["mcnemar_exact_two_sided_p_unadjusted"] == 1.7716986633331544e-7
    assert id_result["verifier_output_changes"]["raw_output_changed"] == 162
    assert id_result["parse_failures"]["verifier_v9"]["verifier_parse_failures"] == 0

    ood_result = report["splits"]["ood"]["text_verifier_v9_vs_trace_v1_fixed_repair_v4"]
    assert (ood_result["v9_success_rate"], ood_result["trace_success_rate"]) == (54 / 162, 27 / 162)
    assert (ood_result["both_success"], ood_result["both_fail"]) == (22, 103)
    assert (ood_result["v9_success_trace_failure"], ood_result["trace_success_v9_failure"]) == (32, 5)
    assert ood_result["mcnemar_exact_two_sided_p_unadjusted"] == 7.427530363202095e-6
    assert ood_result["parse_failures"]["verifier_v9"]["verifier_parse_failures"] == 0
    assert "not a whole-system causal estimate" in " ".join(report["limitations"])
    assert "Independent no-feedback Repair v4" in report["splits"]["id"]["archived_context_conditions_not_part_of_this_verifier_comparison"]
