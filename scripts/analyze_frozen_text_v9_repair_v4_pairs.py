"""Pair the frozen Text Verifier v9 rerun against the archived Trace v1 run.

This is a read-only analysis of the committed per-example records.  The
candidate is keyed by ``base_sample_id`` and must have the same plan, grid, and
candidate SHA in both runs before any paired statistic is calculated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from math import comb
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.executor.executor import execute_plan


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _plan_sha256(plan: list[str]) -> str:
    payload = json.dumps(plan, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _unique_by_base(rows: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    sample_ids: set[str] = set()
    for row in rows:
        base_id = row.get("base_sample_id")
        sample_id = row.get("sample_id")
        if not isinstance(base_id, str) or not base_id:
            raise ValueError(f"{label}: missing base_sample_id")
        if not isinstance(sample_id, str) or not sample_id:
            raise ValueError(f"{label}: missing sample_id")
        if base_id in indexed:
            raise ValueError(f"{label}: duplicate base_sample_id {base_id}")
        if sample_id in sample_ids:
            raise ValueError(f"{label}: duplicate sample_id {sample_id}")
        indexed[base_id] = row
        sample_ids.add(sample_id)
    return indexed


def _paired_success(rows: list[tuple[bool, bool]]) -> dict[str, Any]:
    if not rows:
        raise ValueError("paired comparison requires rows")
    both_success = sum(a and b for a, b in rows)
    both_fail = sum(not a and not b for a, b in rows)
    a_only = sum(a and not b for a, b in rows)
    b_only = sum(not a and b for a, b in rows)
    discordant = a_only + b_only
    p_value = (
        min(1.0, 2.0 * sum(comb(discordant, k) for k in range(min(a_only, b_only) + 1)) / (2**discordant))
        if discordant else None
    )
    n = len(rows)
    a_rate = sum(a for a, _ in rows) / n
    b_rate = sum(b for _, b in rows) / n
    return {
        "n_pairs": n,
        "both_success": both_success,
        "both_fail": both_fail,
        "v9_success_trace_failure": a_only,
        "trace_success_v9_failure": b_only,
        "v9_success_rate": a_rate,
        "trace_success_rate": b_rate,
        "v9_minus_trace_success_rate": a_rate - b_rate,
        "discordant_pairs": discordant,
        "mcnemar_exact_two_sided_p_unadjusted": p_value,
        "mcnemar_applicable": discordant > 0,
    }


def _run_report(root: Path, run: str, split: str) -> dict[str, Any]:
    base = "frozen_text_v9_repair_v4" if run == "verifier_v9" else f"final_pipeline_v4_{split}"
    return _read_json(root / "results" / base / split / "report.json") if run == "verifier_v9" else _read_json(root / "results" / base / "report.json")


def analyze_split(root: Path, split: str) -> dict[str, Any]:
    if split not in {"id", "ood"}:
        raise ValueError(f"unsupported split: {split}")
    v9_rows = _read_jsonl(root / f"results/frozen_text_v9_repair_v4/{split}/records.jsonl")
    trace_rows = _read_jsonl(root / f"results/final_pipeline_v4_{split}/records.jsonl")
    v4_rows = _unique_by_base(trace_rows, f"Trace v1 {split}")
    v9_by_base = _unique_by_base(v9_rows, f"Text Verifier v9 {split}")
    if len(v9_by_base) != 162 or set(v9_by_base) != set(v4_rows):
        raise ValueError(f"{split}: expected 162 matched base_sample_id records")

    v9_report = _run_report(root, "verifier_v9", split)
    trace_report = _run_report(root, "trace_v1", split)
    for label, report in (("Text Verifier v9", v9_report), ("Trace v1", trace_report)):
        if not (report.get("status") == "complete" and report.get("scope") == "test"
                and report.get("formal_test") is True and report.get("symbolic_reference") is False):
            raise ValueError(f"{split}: {label} report has unexpected scope/status")
        summary = report.get("summary", {})
        if summary.get("input_rows") != 162 or summary.get("completed_rows") != 162 or summary.get("error_rows") != 0:
            raise ValueError(f"{split}: {label} report row/error counts mismatch")
    if v9_report.get("data_sha256") != trace_report.get("data_sha256"):
        raise ValueError(f"{split}: V9 and Trace report different candidate input hashes")

    outcomes: list[tuple[bool, bool]] = []
    verifier_raw_changed = verifier_semantic_changed = 0
    verifier_label_changed = verifier_step_changed = verifier_reason_changed = 0
    verifier_parse_changed = 0
    parse_failures = {
        "verifier_v9": {"verifier_attempted": 0, "verifier_parse_failures": 0,
                        "repair_attempted": 0, "repair_parse_failures": 0, "repair_not_called": 0},
        "trace_v1": {"verifier_attempted": 0, "verifier_parse_failures": 0,
                     "repair_attempted": 0, "repair_parse_failures": 0, "repair_not_called": 0},
    }
    reexecuted_results = 0
    for base_id in sorted(v9_by_base):
        new = v9_by_base[base_id]
        old = v4_rows[base_id]
        for key in ("environment_id", "grid", "candidate_plan", "candidate_plan_sha256"):
            if new.get(key) != old.get(key):
                raise ValueError(f"{split} {base_id}: candidate mismatch in {key}")
        if new.get("sample_id") != old.get("sample_id"):
            raise ValueError(f"{split} {base_id}: sample_id mismatch")
        if new.get("candidate_source") != "dataset" or old.get("candidate_source") != "dataset":
            raise ValueError(f"{split} {base_id}: expected Dataset Candidate input")
        if new.get("generation") is not None or old.get("generation") is not None:
            raise ValueError(f"{split} {base_id}: generator was unexpectedly called")
        if _plan_sha256(new["candidate_plan"]) != new["candidate_plan_sha256"]:
            raise ValueError(f"{split} {base_id}: candidate plan SHA-256 mismatch")

        v9_self = new["branches"]["self_feedback"]
        trace_self = old["branches"]["self_feedback"]
        for version, row, branch in (("verifier_v9", new, v9_self), ("trace_v1", old, trace_self)):
            if row.get("status") != "ok":
                raise ValueError(f"{split} {base_id}: {version} run status is not ok")
            verification = branch.get("verification") or {}
            repair = branch.get("repair")
            if type(verification.get("parse_success")) is not bool:
                raise ValueError(f"{split} {base_id}: {version} verifier parse status missing")
            parse_failures[version]["verifier_attempted"] += 1
            parse_failures[version]["verifier_parse_failures"] += not verification["parse_success"]
            if repair is None:
                parse_failures[version]["repair_not_called"] += 1
            else:
                if type(repair.get("parse_success")) is not bool:
                    raise ValueError(f"{split} {base_id}: {version} repair parse status missing")
                parse_failures[version]["repair_attempted"] += 1
                parse_failures[version]["repair_parse_failures"] += not repair["parse_success"]
            result = execute_plan(row["grid"], branch["repaired_plan"])
            if result != branch["final_result"]:
                raise ValueError(f"{split} {base_id}: {version} final result differs from Executor")
            reexecuted_results += 1

        v9_verification = v9_self["verification"]
        trace_verification = trace_self["verification"]
        v9_semantic = (v9_verification.get("parse_success"), v9_verification.get("valid"),
                       v9_verification.get("first_error_step"), v9_verification.get("reason"))
        trace_semantic = (trace_verification.get("parse_success"), trace_verification.get("valid"),
                          trace_verification.get("first_error_step"), trace_verification.get("reason"))
        verifier_raw_changed += v9_verification.get("raw_output") != trace_verification.get("raw_output")
        verifier_semantic_changed += v9_semantic != trace_semantic
        verifier_label_changed += v9_verification.get("valid") != trace_verification.get("valid")
        verifier_step_changed += v9_verification.get("first_error_step") != trace_verification.get("first_error_step")
        verifier_reason_changed += v9_verification.get("reason") != trace_verification.get("reason")
        verifier_parse_changed += v9_verification.get("parse_success") != trace_verification.get("parse_success")
        outcomes.append((v9_self["final_result"]["success"], trace_self["final_result"]["success"]))

    paired = _paired_success(outcomes)
    paired["verifier_output_changes"] = {
        "raw_output_changed": verifier_raw_changed,
        "semantic_feedback_changed_parse_valid_step_reason": verifier_semantic_changed,
        "valid_label_changed": verifier_label_changed,
        "first_error_step_changed": verifier_step_changed,
        "reason_changed": verifier_reason_changed,
        "parse_status_changed": verifier_parse_changed,
    }
    paired["parse_failures"] = parse_failures
    paired["executor_reexecuted_self_feedback_final_results"] = reexecuted_results

    # These archived conditions are context only: the independent no-feedback
    # model and executor-feedback model are separate conditions/checkpoints.
    context = {}
    for name, rows in (("Executor-feedback Repair v4", v4_rows), ("Independent no-feedback Repair v4", v4_rows)):
        key = "executor_feedback" if name.startswith("Executor") else "no_feedback"
        count = sum(bool(row["branches"][key]["final_result"]["success"]) for row in rows.values())
        context[name] = {"successes": count, "n": len(rows), "success_rate": count / len(rows)}

    return {
        "split": split,
        "candidate_pairs": len(outcomes),
        "matched_base_sample_ids": len(set(v9_by_base) & set(v4_rows)),
        "matched_sample_ids": len(set(r["sample_id"] for r in v9_rows) & set(r["sample_id"] for r in trace_rows)),
        "candidate_sha256_equal_for_all_pairs": True,
        "candidate_sha256_recomputed_for_all_pairs": True,
        "candidate_grid_and_plan_equal_for_all_pairs": True,
        "test_input_sha256": v9_report["data_sha256"],
        "text_verifier_v9_vs_trace_v1_fixed_repair_v4": paired,
        "archived_context_conditions_not_part_of_this_verifier_comparison": context,
    }


def build_report(root: Path = ROOT) -> dict[str, Any]:
    split_results = {split: analyze_split(root, split) for split in ("id", "ood")}
    id_bases = set(_unique_by_base(_read_jsonl(root / "results/frozen_text_v9_repair_v4/id/records.jsonl"), "V9 ID"))
    ood_bases = set(_unique_by_base(_read_jsonl(root / "results/frozen_text_v9_repair_v4/ood/records.jsonl"), "V9 OOD"))
    if id_bases != ood_bases:
        raise ValueError("V9 ID and OOD base_sample_id sets differ")
    return {
        "analysis_id": "frozen-text-verifier-v9-vs-trace-v1-repair-v4-seed42",
        "source_records": {
            "verifier_v9_id": "results/frozen_text_v9_repair_v4/id/records.jsonl",
            "verifier_v9_ood": "results/frozen_text_v9_repair_v4/ood/records.jsonl",
            "trace_v1_id": "results/final_pipeline_v4_id/records.jsonl",
            "trace_v1_ood": "results/final_pipeline_v4_ood/records.jsonl",
        },
        "pair_key": "base_sample_id",
        "estimand": "Self-feedback success difference with the Repair v4 checkpoint and candidate inputs held fixed; only the Verifier differs.",
        "statistical_method": "Exact two-sided McNemar test on matched per-sample final success booleans; p-values are unadjusted.",
        "mcnemar_applicability": "Matched binary success outcomes are paired by base_sample_id; each split has 162 unique pairs. The test assesses discordant-pair symmetry, assumes independent pairs, and is reported separately for ID and OOD without multiplicity adjustment.",
        "verifier_v9_inference_runtime": {
            "device": "CPU",
            "pytorch": "2.6.0",
            "transformers": "4.57.6",
            "evidence": "results/frozen_text_v9_repair_v4/README.md",
            "does_not_describe_training_hardware": True,
        },
        "limitations": [
            "Both frozen ID/OOD splits had already been evaluated; this is a post-hoc paired rerun, not a fresh blind test.",
            "This contrast changes only the self-feedback verifier while holding Repair v4 fixed; it is not a whole-system causal estimate.",
            "Executor-feedback Repair v4 and independent no-feedback Repair v4 are reported as separate archived context conditions and are not pooled into the verifier contrast.",
            "The V9 inference run is recorded on CPU; earlier training runs were on HPC/CUDA where specified. Inference and training hardware records are not interchangeable.",
            "Exact McNemar p-values are descriptive, unadjusted for the two split-wise comparisons.",
        ],
        "id_ood_pairing": {"id_base_sample_ids": len(id_bases), "ood_base_sample_ids": len(ood_bases),
                           "sets_equal": True, "paired_count": len(id_bases)},
        "splits": split_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "results/frozen_text_v9_repair_v4_paired_analysis.json")
    args = parser.parse_args(argv)
    report = build_report(args.repo.resolve())
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
