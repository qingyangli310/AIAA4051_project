from __future__ import annotations

from pathlib import Path

from scripts.audit_member_a_closeout import audit, audit_executor_contract


def test_executor_protocol_contract_including_valid_vs_success():
    report = audit_executor_contract()
    assert report["status"] == "passed"
    assert report["error_step_indexing"] == "0-based"
    assert report["goal_not_reached"] == {"valid": True, "success": False, "step": "len(plan)"}
    assert report["checks"]["first_error_after_prefix"]["first_error_step"] == 1
    assert report["c_adapter_matches"] is True


def test_closeout_audit_checks_available_data_and_marks_protected_heldout_unverified(tmp_path: Path):
    report = audit(ppnl_root=tmp_path / "official_ppnl_not_materialized")
    assert report["overall_status"] == "PASS_WITH_UNVERIFIED_ITEMS"
    assert report["data_splits"]["train"]["rows"] == 17510
    assert report["data_splits"]["dev"]["rows"] == 2517
    assert report["data_splits"]["train"]["shortest_bfs_and_executor_verified"] == 17510
    assert report["data_splits"]["dev"]["nonoptimal_executor_verified"] == 2517
    assert report["data_splits"]["heldout_test"]["status"] == "UNVERIFIED_PROTECTED_PAYLOAD_UNAVAILABLE"
    assert report["derived_frozen_artifacts"]["checked_count"] == 25
    assert report["excluded_manifest"]["count"] == 511
    assert report["formal_id_ood"]["id_rows"] == report["formal_id_ood"]["ood_rows"] == 162
    assert report["formal_id_ood"]["candidate_executor_checks"] == 324
    assert report["formal_id_ood"]["condition_final_executor_checks"] == 1620
