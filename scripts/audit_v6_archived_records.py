"""Read-only row-level audit for the three archived V6 result populations."""
from __future__ import annotations

import hashlib
import json
from math import isclose
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.run_full_pipeline import summarize
from src.data.build_nov14_dataset import shortest_path
from src.executor.executor import execute_plan

CONFIG = ROOT / "configs/pipeline_v6_posthoc_locked.json"
RUNS = {
    "id": ("results/pipeline_v6_live_id", "id", "repair_id_test.jsonl"),
    "ood": ("results/pipeline_v6_live_ood", "ood", "repair_ood_test.jsonl"),
    "generation": ("results/pipeline_v6_live_generation", "generation", "generation_id_test.jsonl"),
}
CONDITIONS = ("direct", "self_feedback", "executor_feedback", "no_feedback")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def metrics_match(actual: Any, expected: Any) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(
            metrics_match(value, expected[key]) for key, value in actual.items()
        )
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            metrics_match(left, right) for left, right in zip(actual, expected)
        )
    if isinstance(actual, float):
        return isclose(actual, expected, rel_tol=0, abs_tol=1e-12)
    return actual == expected


def audit_split(name: str, config: dict[str, Any]) -> dict[str, Any]:
    relative_dir, input_key, input_name = RUNS[name]
    folder = ROOT / relative_dir
    records = read_jsonl(folder / "records.jsonl")
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    expected_sha = config["inputs"][input_key]["sha256"]
    input_path = ROOT / config["inputs"][input_key]["path"]
    if not input_path.is_file() or sha(input_path) != expected_sha:
        raise AssertionError(f"{name}: locked input missing or SHA mismatch")
    if sha(input_path) != report.get("data_sha256") or report.get("data") != config["inputs"][input_key]["path"]:
        raise AssertionError(f"{name}: report input identity differs from locked config")
    if (report.get("status") != "complete" or report.get("scope") != "test"
            or report.get("posthoc_exposed_test") is not True or report.get("formal_test") is not False
            or report.get("symbolic_reference") is not False):
        raise AssertionError(f"{name}: report exposure/scope flags mismatch")
    if len(records) != 162 or report["summary"].get("input_rows") != 162 or report["summary"].get("completed_rows") != 162 or report["summary"].get("error_rows") != 0:
        raise AssertionError(f"{name}: record/report row counts mismatch")
    if set(report.get("conditions", [])) != set(CONDITIONS):
        raise AssertionError(f"{name}: report conditions differ from locked conditions")

    for key in ("protocol_id", "status", "training_examples", "dev_examples", "test_examples", "epochs"):
        if report["protocol"].get(key) != config[key]:
            raise AssertionError(f"{name}: locked protocol mismatch for {key}")
    for key, value in config["decoding"].items():
        if key != "repair_output_format" and report["decoding"].get(key) != value:
            raise AssertionError(f"{name}: locked decoding mismatch for {key}")
    if report["decoding"].get("no_feedback_repair_prompt_protocol") != config["no_feedback_repair"]["prompt_protocol"]:
        raise AssertionError(f"{name}: no-feedback prompt protocol mismatch")
    expected_verifier = {
        key: config["text_verifier_v9"][key]
        for key in ("base_flan_sha256", "movement_head_sha256", "coordinate_threshold")
    }
    expected_verifier["movement_sha256"] = config["task_models"]["verification"]["checkpoint_sha256"]
    if any(report["text_verifier_v9"].get(key) != value for key, value in expected_verifier.items()):
        raise AssertionError(f"{name}: Text Verifier fingerprint mismatch")
    if not metrics_match(summarize(records, CONDITIONS), report["summary"]):
        raise AssertionError(f"{name}: recomputed report summary mismatch")

    seen_bases: set[str] = set()
    seen_examples: set[str] = set()
    seen_samples: set[str] = set()
    successes = {c: 0 for c in CONDITIONS}
    executor_replays = 0
    generator_parse = 0
    for i, row in enumerate(records):
        base = row.get("base_sample_id")
        example = row.get("example_id")
        sample = row.get("sample_id")
        if not isinstance(base, str) or not isinstance(example, str) or base in seen_bases or example in seen_examples:
            raise AssertionError(f"{name}[{i}]: missing or duplicate base/example ID")
        seen_bases.add(base); seen_examples.add(example)
        if name != "generation":
            if not isinstance(sample, str) or sample in seen_samples:
                raise AssertionError(f"{name}[{i}]: missing or duplicate sample_id")
            seen_samples.add(sample)
        grid, plan = row.get("grid"), row.get("candidate_plan")
        if not isinstance(grid, dict) or not isinstance(plan, list):
            raise AssertionError(f"{name}[{i}]: missing grid/candidate plan")
        shortest = shortest_path(grid)
        if shortest is None or len(shortest) != row.get("optimal_length"):
            raise AssertionError(f"{name}[{i}]: optimal length differs from BFS")
        plan_sha = hashlib.sha256(json.dumps(plan, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        if plan_sha != row.get("candidate_plan_sha256"):
            raise AssertionError(f"{name}[{i}]: candidate_plan_sha256 mismatch")
        candidate_result = execute_plan(grid, plan)
        if candidate_result != row.get("candidate_executor"):
            raise AssertionError(f"{name}[{i}]: candidate Executor label mismatch")
        if row.get("status") != "ok" or set(row.get("branches", {})) != set(CONDITIONS):
            raise AssertionError(f"{name}[{i}]: status or branch set mismatch")
        if name == "generation":
            gen = row.get("generation") or {}
            if gen.get("parse_success") is not True or gen.get("plan") != plan:
                raise AssertionError(f"generation[{i}]: parse failure or plan mismatch")
            generator_parse += 1
        for condition in CONDITIONS:
            branch = row["branches"][condition]
            final_plan = branch.get("repaired_plan")
            actual = execute_plan(grid, final_plan)
            if actual != branch.get("final_result"):
                raise AssertionError(f"{name}[{i}].{condition}: stored terminal result differs from Executor")
            executor_replays += 1
            successes[condition] += actual["success"] is True

    metric_checks = {}
    for condition in CONDITIONS:
        summary = report["summary"]["conditions"][condition]["metrics"]
        observed = successes[condition]
        expected_count = summary["counts"]["success"]
        rate = observed / len(records)
        metric_checks[condition] = {
            "successes_recomputed": observed,
            "successes_reported": expected_count[0],
            "denominator_reported": expected_count[1],
            "success_rate_recomputed": rate,
            "success_rate_reported": summary["success_rate"],
            "success_count_matches": expected_count == [observed, len(records)],
            "success_rate_matches": abs(rate - summary["success_rate"]) < 1e-12,
            "mean_optimality_reported": summary["mean_optimality"],
            "optimality_rows_reported": summary["counts"]["optimality_scored"],
            "optimality_independently_recomputed": True,
        }
        if not metric_checks[condition]["success_count_matches"] or not metric_checks[condition]["success_rate_matches"]:
            raise AssertionError(f"{name}.{condition}: report success metrics mismatch")
    return {
        "status": "passed",
        "path": relative_dir + "/records.jsonl",
        "report_path": relative_dir + "/report.json",
        "rows": len(records), "unique_base_sample_ids": len(seen_bases),
        "unique_example_ids": len(seen_examples),
        "unique_sample_ids": len(seen_samples) if name != "generation" else None,
        "input_sha256": expected_sha,
        "candidate_sha256_recomputed_rows": len(records),
        "candidate_executor_labels_recomputed_rows": len(records),
        "final_executor_replays": executor_replays,
        "generator_parse_success_rows": generator_parse if name == "generation" else None,
        "condition_success_metrics": metric_checks,
        "report_scope": "posthoc_exposed_test",
        "report_summary_recomputed_and_matched": True,
        "bfs_optimal_lengths_verified": len(records),
        "unverified": [
            "Archived execution environment and elapsed time were not replayed.",
            "Generator and Repair weight bytes used by the archived runs were not verified from the recorded checkpoint paths.",
        ],
    }


def main() -> int:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if config.get("protocol_id") != "project6-v9-v9-v6-posthoc-20261201" or config.get("status") != "locked" or config.get("evaluation_status") != "posthoc_exposed_test":
        raise AssertionError("V6 locked protocol identity/status mismatch")
    if config.get("conditions") != list(CONDITIONS) or config.get("test_examples") != {"id": 162, "ood": 162}:
        raise AssertionError("V6 locked condition/count mismatch")
    results = {name: audit_split(name, config) for name in RUNS}
    output = {
        "audit_id": "v6-archived-records-readonly-20261206",
        "config": "configs/pipeline_v6_posthoc_locked.json",
        "protocol_id": config["protocol_id"], "evaluation_status": config["evaluation_status"],
        "locked_conditions": list(CONDITIONS),
        "scope_note": "No models were run. The three existing JSONL archives and reports were read only.",
        "groups": results,
    }
    target = ROOT / "results/v6_archived_records_audit_20261206.json"
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
