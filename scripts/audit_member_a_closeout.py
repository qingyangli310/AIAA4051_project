"""Read-only data, Executor, and frozen-protocol audit for Member A closeout.

The command writes only its new audit JSON. It never regenerates or updates
frozen data, manifests, or existing experiment outputs. A protected, locally
absent Held-out payload is reported as UNVERIFIED rather than passed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_final_pipeline_results import audit as audit_formal_results
from src.data.build_nov14_dataset import shortest_path
from src.data.environment import base_sample_id, environment_id
from src.data.load_ppnl import FILES, REQUIRED as PPNL_REQUIRED, load_ppnl
from src.data.ppnl_io import load_json, load_jsonl
from src.executor.executor import Executor, execute_plan

FREEZE_ID = "project6-6x6-seed42-20261116"
PPNL_COMMIT = "5fd0376fc50ae9860bc986085165ebac5675fd44"
EXPECTED_SPLITS = {
    "train": {"rows": 17510, "environments": 572},
    "dev": {"rows": 2517, "environments": 82},
    "heldout_test": {"rows": 4989, "environments": 163},
}
FORMAL_CONDITION_COUNT = 5


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _grid(row: dict[str, Any]) -> dict[str, Any]:
    return {key: row[key] for key in ("environment_id", "rows", "cols", "start", "goal", "obstacles")}


def audit_executor_contract() -> dict[str, Any]:
    grid = {"rows": 2, "cols": 2, "start": [0, 0], "goal": [1, 1], "obstacles": [[0, 1]]}
    checks = {
        "success": (grid, ["down", "right"], True, True, None, None, None),
        "obstacle_collision": (grid, ["right"], False, False, 0, "obstacle_collision", False),
        "out_of_bounds": (grid, ["up"], False, False, 0, "out_of_bounds", False),
        "invalid_action_token": (grid, ["jump"], False, False, 0, "invalid_action_token", False),
        "goal_not_reached_empty": (grid, [], True, False, 0, "goal_not_reached", True),
        "first_error_after_prefix": (grid, ["down", "jump"], False, False, 1, "invalid_action_token", False),
    }
    outcomes = {}
    for name, (case_grid, plan, valid, success, step, reason, _) in checks.items():
        result = execute_plan(case_grid, plan)
        if (result["valid"], result["success"], result["first_error_step"], result["reason"]) != (
            valid, success, step, reason
        ):
            raise AssertionError(f"Executor contract case failed: {name}: {result}")
        if name == "goal_not_reached_empty" and result.get("goal_not_reached_step_convention") != "len(plan) (0-based)":
            raise AssertionError("goal_not_reached step convention changed")
        outcomes[name] = {key: result[key] for key in ("valid", "success", "first_error_step", "reason", "executed_steps")}
    adapter = Executor().execute(grid, ["down", "right"])
    if adapter != execute_plan(grid, ["down", "right"]):
        raise AssertionError("C Executor adapter differs from canonical execute_plan")
    return {
        "status": "passed",
        "coordinate_order": "[row, col]",
        "error_step_indexing": "0-based",
        "goal_not_reached": {"valid": True, "success": False, "step": "len(plan)"},
        "normalization_per_protocol": {"strip_outer_whitespace": True, "lowercase_action_tokens": True,
                                        "invalid_tokens_rejected_without_substitution": True},
        "checks": outcomes,
        "c_adapter_matches": True,
    }


def _audit_derived_artifacts(repo: Path, freeze: dict[str, Any],
                             external_files: dict[str, Path] | None = None) -> dict[str, Any]:
    checked: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for relative, expected_sha in freeze["derived_file_sha256"].items():
        path = repo / relative
        if not path.is_file() and external_files and relative in external_files:
            path = external_files[relative]
        if not path.is_file():
            missing.append(relative)
            continue
        actual_sha = sha256_file(path)
        if actual_sha != expected_sha:
            raise AssertionError(f"derived frozen artifact SHA-256 mismatch: {relative}")
        checked[relative] = {"status": "passed", "sha256": actual_sha}
    allowed_missing = ["data/processed/nov14/heldout_test.jsonl"]
    unexpected = sorted(set(missing) - set(allowed_missing))
    if unexpected:
        raise AssertionError(f"unexpected missing derived artifacts: {unexpected}")
    return {"checked_count": len(checked), "checks": checked, "missing": missing,
            "heldout_payload_missing_is_reported_unverified": missing == allowed_missing}


def _audit_available_split(repo: Path, split: str, freeze: dict[str, Any], split_manifest: dict[str, Any],
                           source_records: dict[str, int], path_override: Path | None = None) -> dict[str, Any] | None:
    relative = f"data/processed/nov14/{split}.jsonl"
    path = path_override if path_override is not None else repo / relative
    if not path.is_file():
        return None
    expected = EXPECTED_SPLITS[split]
    actual_sha = sha256_file(path)
    expected_sha = freeze["derived_file_sha256"][relative]
    if actual_sha != expected_sha:
        raise AssertionError(f"{relative}: SHA-256 differs from frozen Manifest")
    rows = load_jsonl(path)
    if len(rows) != expected["rows"] or split_manifest.get("sample_count") != expected["rows"]:
        raise AssertionError(f"{split}: row count differs from frozen Manifest")
    if split_manifest.get("split") != split or split_manifest.get("seed") != 42:
        raise AssertionError(f"{split}: split name or seed mismatch")
    manifest_bases = split_manifest.get("base_sample_ids", [])
    if len(manifest_bases) != len(rows) or len(set(manifest_bases)) != len(manifest_bases):
        raise AssertionError(f"{split}: manifest base_sample_id list is incomplete or duplicated")
    seen_bases: set[str] = set()
    seen_sources: set[tuple[str, int]] = set()
    actual_envs: set[str] = set()
    shortest_checked = nonoptimal_checked = unavailable_nonoptimal = official_checked = 0
    for index, row in enumerate(rows):
        required = {
            "environment_id", "rows", "cols", "start", "goal", "obstacles", "plan", "source_file",
            "source_index", "base_sample_id", "official_plan", "shortest_plan", "shortest_length",
            "official_length", "official_optimal", "shortest_executor_label",
        }
        missing = required - row.keys()
        if missing:
            raise AssertionError(f"{split}[{index}]: missing fields {sorted(missing)}")
        canonical = environment_id(row["rows"], row["cols"], row["obstacles"])
        if row["environment_id"] != canonical:
            raise AssertionError(f"{split}[{index}]: canonical environment_id mismatch")
        expected_base = base_sample_id(PPNL_COMMIT, row["source_file"], row["source_index"])
        if row["base_sample_id"] != expected_base:
            raise AssertionError(f"{split}[{index}]: base_sample_id source mismatch")
        if row["source_file"] not in source_records or type(row["source_index"]) is not int:
            raise AssertionError(f"{split}[{index}]: invalid source_file/source_index")
        if not 0 <= row["source_index"] < source_records[row["source_file"]]:
            raise AssertionError(f"{split}[{index}]: source_index outside source file")
        source_key = (row["source_file"], row["source_index"])
        if row["base_sample_id"] in seen_bases or source_key in seen_sources:
            raise AssertionError(f"{split}[{index}]: duplicate base sample or source record")
        seen_bases.add(row["base_sample_id"])
        seen_sources.add(source_key)
        actual_envs.add(row["environment_id"])
        grid = _grid(row)
        shortest = shortest_path(grid)
        if shortest is None or shortest != row["shortest_plan"] or row["shortest_length"] != len(shortest):
            raise AssertionError(f"{split}[{index}]: stored shortest path differs from deterministic BFS")
        shortest_result = execute_plan(grid, row["shortest_plan"])
        if not shortest_result["valid"] or not shortest_result["success"] or shortest_result != row["shortest_executor_label"]:
            raise AssertionError(f"{split}[{index}]: shortest Executor label mismatch")
        shortest_checked += 1
        official_result = execute_plan(grid, row["official_plan"])
        if (not official_result["valid"] or not official_result["success"]
                or row["official_length"] != len(row["official_plan"])
                or row["official_optimal"] != (len(row["official_plan"]) == len(shortest))):
            raise AssertionError(f"{split}[{index}]: official path/optimality mismatch")
        official_checked += 1
        if "nonoptimal_plan" in row:
            result = execute_plan(grid, row["nonoptimal_plan"])
            if (not result["valid"] or not result["success"]
                    or len(row["nonoptimal_plan"]) <= len(shortest)
                    or result != row.get("nonoptimal_executor_label")):
                raise AssertionError(f"{split}[{index}]: nonoptimal path is invalid or mislabeled")
            nonoptimal_checked += 1
        elif row.get("nonoptimal_unavailable") is True:
            unavailable_nonoptimal += 1
        else:
            raise AssertionError(f"{split}[{index}]: nonoptimal path status is missing")
    if manifest_bases != [row["base_sample_id"] for row in rows]:
        raise AssertionError(f"{split}: Manifest base_sample_id order differs from JSONL")
    expected_env_list = set(split_manifest.get("environment_ids", []))
    if actual_envs != expected_env_list or len(actual_envs) != expected["environments"]:
        raise AssertionError(f"{split}: environment IDs/count differ from split Manifest")
    if split_manifest.get("environment_count") != len(actual_envs):
        raise AssertionError(f"{split}: environment count metadata mismatch")
    return {
        "status": "passed",
        "path": relative,
        "rows": len(rows),
        "environment_count": len(actual_envs),
        "sha256": actual_sha,
        "base_sample_id_unique": True,
        "source_file_index_unique": True,
        "canonical_environment_ids_verified": len(rows),
        "base_sample_id_provenance_verified": len(rows),
        "shortest_bfs_and_executor_verified": shortest_checked,
        "official_plan_executor_verified": official_checked,
        "nonoptimal_executor_verified": nonoptimal_checked,
        "nonoptimal_unavailable_and_explicit": unavailable_nonoptimal,
    }


def _audit_ppnl_sources(
    ppnl_root: Path, freeze: dict[str, Any], excluded: dict[str, Any]
) -> dict[str, Any] | tuple[dict[str, Any], dict[str, int]]:
    if not ppnl_root.is_dir():
        return {"status": "UNVERIFIED", "reason": f"source directory missing: {ppnl_root}"}
    ppnl_repo = ppnl_root.parents[1]
    commit = subprocess.check_output(["git", "-C", str(ppnl_repo), "rev-parse", "HEAD"], text=True).strip()
    if commit != PPNL_COMMIT or freeze["ppnl"]["commit"] != PPNL_COMMIT:
        raise AssertionError(f"PPNL commit mismatch: {commit}")
    source_info: dict[str, int] = {}
    actual_excluded: set[tuple[str, int]] = set()
    output_files = []
    expected_meta = {item["file"]: item for item in freeze["ppnl"]["files"]}
    if set(expected_meta) != set(FILES):
        raise AssertionError("frozen Manifest does not describe all seven official PPNL files")
    for name in FILES:
        path = ppnl_root / name
        if not path.is_file():
            raise AssertionError(f"missing PPNL source file {path}")
        actual_sha = sha256_file(path)
        if actual_sha != expected_meta[name]["sha256"]:
            raise AssertionError(f"PPNL source checksum mismatch: {name}")
        loaded = load_ppnl(path)
        if loaded["total"] != expected_meta[name]["records"]:
            raise AssertionError(f"PPNL source record count mismatch: {name}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        missing_required = sum(not isinstance(row, dict) or any(key not in row for key in PPNL_REQUIRED) for row in raw)
        if missing_required != expected_meta[name]["required_fields_missing"]:
            raise AssertionError(f"PPNL required-field count differs from Manifest: {name}")
        if len(loaded["records"]) != expected_meta[name]["converted"] or len(loaded["issues"]) != expected_meta[name]["unreachable_excluded"]:
            raise AssertionError(f"PPNL conversion/exclusion count differs from Manifest: {name}")
        for issue in loaded["issues"]:
            if "unreachable_source" not in issue["error"]:
                raise AssertionError(f"PPNL non-unreachable conversion issue in {name}:{issue['source_index']}")
            actual_excluded.add((name, issue["source_index"]))
        source_info[name] = loaded["total"]
        output_files.append({"file": name, "records": loaded["total"], "converted": len(loaded["records"]),
                             "unreachable_excluded": len(loaded["issues"]), "required_fields_missing": missing_required,
                             "sha256": actual_sha})
    manifest_excluded = excluded.get("records", [])
    expected_excluded = {(row.get("source_file"), row.get("source_index")) for row in manifest_excluded}
    if excluded.get("source_commit") != PPNL_COMMIT or excluded.get("count") != 511 or len(expected_excluded) != 511:
        raise AssertionError("excluded_manifest identity/count mismatch")
    if actual_excluded != expected_excluded:
        raise AssertionError("excluded_manifest source positions differ from current PPNL conversion issues")
    totals = {"raw_records": sum(x["records"] for x in output_files),
              "converted_records": sum(x["converted"] for x in output_files),
              "unreachable_excluded": len(actual_excluded)}
    expected_totals = {"raw_records": freeze["ppnl"]["raw_records"],
                       "converted_records": freeze["ppnl"]["converted_records"],
                       "unreachable_excluded": freeze["ppnl"]["excluded_unreachable"]}
    if totals != expected_totals:
        raise AssertionError(f"aggregate PPNL source totals differ from frozen manifest: {totals}")
    return {"status": "passed", "source": freeze["ppnl"]["repository_url"],
            "commit": commit, "files": output_files,
            **totals, "excluded_manifest_positions_exact": True}, source_info


def _audit_excluded(excluded: dict[str, Any]) -> dict[str, Any]:
    rows = excluded.get("records", [])
    keys = [(row.get("source_file"), row.get("source_index")) for row in rows]
    if excluded.get("source_commit") != PPNL_COMMIT or excluded.get("count") != 511 or len(rows) != 511:
        raise AssertionError("excluded_manifest must contain the 511 frozen unreachable records")
    if any(not isinstance(source, str) or type(index) is not int for source, index in keys) or len(set(keys)) != len(rows):
        raise AssertionError("excluded_manifest contains missing/duplicate source provenance")
    return {"status": "passed", "count": len(rows), "all_have_source_file_and_index": True,
            "source_file_index_pairs_unique": True, "source_commit": excluded["source_commit"]}


def audit(repo: Path = ROOT, ppnl_root: Path | None = None,
          heldout_payload: Path | None = None) -> dict[str, Any]:
    repo = repo.resolve()
    if ppnl_root is None:
        ppnl_root = repo.parent / "ppnl_official/ppnl-spatial-temporal-reasoning/single_goal"
    ppnl_root = ppnl_root.resolve()
    freeze = load_json(repo / "data/manifests/frozen_dataset_20261116.json")
    if freeze.get("freeze_id") != FREEZE_ID or freeze.get("seed") != 42 or freeze.get("ppnl", {}).get("commit") != PPNL_COMMIT:
        raise AssertionError("frozen Manifest identity/seed/source mismatch")
    heldout_payload = heldout_payload.resolve() if heldout_payload else None
    relative_heldout = "data/processed/nov14/heldout_test.jsonl"
    external_files = ({relative_heldout: heldout_payload}
                      if heldout_payload and heldout_payload.is_file() else None)
    derived_artifact_audit = _audit_derived_artifacts(repo, freeze, external_files)
    source_counts = {entry["file"]: entry["records"] for entry in freeze["ppnl"]["files"]}
    split_manifests = {name: load_json(repo / f"data/manifests/{name}.json") for name in EXPECTED_SPLITS}
    split_results = {}
    split_envs = {}
    split_bases = {}
    split_sources = {}
    for split in ("train", "dev"):
        result = _audit_available_split(repo, split, freeze, split_manifests[split], source_counts)
        if result is None:
            raise AssertionError(f"required frozen split missing locally: {split}")
        rows = load_jsonl(repo / result["path"])
        split_envs[split] = {row["environment_id"] for row in rows}
        split_bases[split] = {row["base_sample_id"] for row in rows}
        split_sources[split] = {(row["source_file"], row["source_index"]) for row in rows}
        split_results[split] = result
    if split_envs["train"] & split_envs["dev"]:
        raise AssertionError("Train/Dev environment leakage")
    if split_bases["train"] & split_bases["dev"] or split_sources["train"] & split_sources["dev"]:
        raise AssertionError("Train/Dev sample-source leakage")

    heldout_manifest = split_manifests["heldout_test"]
    if (heldout_manifest.get("split") != "heldout_test" or heldout_manifest.get("seed") != 42
            or heldout_manifest.get("sample_count") != EXPECTED_SPLITS["heldout_test"]["rows"]
            or heldout_manifest.get("environment_count") != EXPECTED_SPLITS["heldout_test"]["environments"]):
        raise AssertionError("Held-out split manifest identity mismatch")
    heldout_envs = set(heldout_manifest.get("environment_ids", []))
    if len(heldout_envs) != EXPECTED_SPLITS["heldout_test"]["environments"]:
        raise AssertionError("Held-out environment list count mismatch")
    heldout_relative = "data/processed/nov14/heldout_test.jsonl"
    heldout_expected_sha = freeze["derived_file_sha256"][heldout_relative]
    heldout_local = _audit_available_split(repo, "heldout_test", freeze, heldout_manifest, source_counts,
                                           heldout_payload)
    if heldout_local is None:
        heldout_status = {
            "status": "UNVERIFIED_PROTECTED_PAYLOAD_UNAVAILABLE",
            "path": heldout_relative,
            "audited_from_separate_authorized_local_copy": bool(heldout_payload),
            "manifest_rows": heldout_manifest.get("sample_count"),
            "manifest_environment_count": heldout_manifest.get("environment_count"),
            "manifest_sha256": heldout_expected_sha,
            "reason": "Full frozen Held-out JSONL is absent in this checkout; only the checked manifest and formal paired candidate inputs are available.",
        }
    else:
        heldout_rows = load_jsonl(heldout_payload if heldout_payload else repo / heldout_relative)
        split_envs["heldout_test"] = {row["environment_id"] for row in heldout_rows}
        split_bases["heldout_test"] = {row["base_sample_id"] for row in heldout_rows}
        split_sources["heldout_test"] = {(row["source_file"], row["source_index"]) for row in heldout_rows}
        heldout_status = heldout_local
    if heldout_envs & (split_envs["train"] | split_envs["dev"]):
        raise AssertionError("Held-out manifest environment overlaps Train or Dev")
    if heldout_status.get("status") == "passed" and (
        split_bases["heldout_test"] & (split_bases["train"] | split_bases["dev"])
        or split_sources["heldout_test"] & (split_sources["train"] | split_sources["dev"])
    ):
        raise AssertionError("Held-out sample provenance overlaps Train or Dev")

    excluded = load_json(repo / "data/manifests/excluded_manifest.json")
    excluded_summary = _audit_excluded(excluded)
    ppnl_result = _audit_ppnl_sources(ppnl_root, freeze, excluded)
    if isinstance(ppnl_result, tuple):
        ppnl_summary, source_counts_actual = ppnl_result
        if source_counts_actual != source_counts:
            raise AssertionError("source file record counts differ from frozen Manifest")
    else:
        ppnl_summary = ppnl_result

    formal_results, formal_summary = audit_formal_results(repo)
    test_envs = {split: {row["environment_id"] for row in formal_results[split]} for split in ("id", "ood")}
    if not test_envs["id"] <= heldout_envs or not test_envs["ood"] <= heldout_envs:
        raise AssertionError("formal ID/OOD environments are not contained in Held-out manifest")
    if test_envs["id"] != test_envs["ood"]:
        raise AssertionError("formal ID/OOD environment sets differ")

    tracked = subprocess.check_output(["git", "-C", str(repo), "ls-files"], text=True).splitlines()
    raw_tracked = [path for path in tracked if (path.startswith("data/raw/") and not path.endswith("README.md")
                                                  and not path.endswith(".gitkeep"))
                   or Path(path).name in FILES]
    if raw_tracked:
        raise AssertionError(f"raw PPNL source data is tracked in Git: {raw_tracked[:5]}")
    # Parse budget independently using PyYAML when available; the existing test
    # suite also validates the frozen protocol schema.
    import yaml
    final_protocol = yaml.safe_load((repo / "configs/final_pipeline_v4_locked.yaml").read_text(encoding="utf-8"))
    task_counts = final_protocol["training_examples"]
    training_total = sum(task_counts.values())
    if training_total > 4000 or final_protocol["dev_examples"]["generation"] + final_protocol["dev_examples"]["verification"] + final_protocol["dev_examples"]["repair"] > 200:
        raise AssertionError("locked V4 training or development budget exceeds protocol")
    return {
        "audit_id": "member-a-engineering-closeout-20261205",
        "audit_scope": "read-only; frozen inputs, manifests, and existing experiment records were not modified",
        "freeze": {"freeze_id": FREEZE_ID, "seed": 42, "ppnl_commit": PPNL_COMMIT,
                   "train_dev_environment_split_pairwise_disjoint": True,
                   "heldout_environment_manifest_disjoint_from_train_dev": True,
                   "train_dev_budget_per_locked_v4_config": {"training_examples": task_counts, "training_total": training_total,
                                                               "dev_examples": final_protocol["dev_examples"],
                                                               "dev_total": sum(final_protocol["dev_examples"].values())}},
        "data_splits": {"train": split_results["train"], "dev": split_results["dev"], "heldout_test": heldout_status},
        "derived_frozen_artifacts": derived_artifact_audit,
        "excluded_manifest": excluded_summary,
        "ppnl_source_audit": ppnl_summary,
        "executor_protocol_audit": audit_executor_contract(),
        "formal_v4_result_audit": formal_summary,
        "formal_id_ood": {
            "id_rows": formal_summary["id"]["rows"], "ood_rows": formal_summary["ood"]["rows"],
            "id_ood_environment_sets_equal": True,
            "test_environments_within_heldout_manifest": True,
            "test_environments_disjoint_from_train_dev": formal_summary["environment_isolation"]["test_disjoint_from_train_dev"],
            "candidate_executor_checks": sum(formal_summary[split]["rows"] for split in ("id", "ood")),
            "condition_final_executor_checks": sum(
                summary["rows"] * FORMAL_CONDITION_COUNT
                for summary in (formal_summary["id"], formal_summary["ood"])
            ),
        },
        "raw_ppnl_files_tracked_in_git": False,
        "overall_status": "PASS_WITH_UNVERIFIED_ITEMS"
        if heldout_status["status"] != "passed" or ppnl_summary["status"] != "passed" else "PASS",
        "unverified_items": (
            ([] if heldout_status["status"] == "passed" else [heldout_status["reason"]])
            + ([] if ppnl_summary["status"] == "passed" else [ppnl_summary["reason"]])
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--ppnl-root", type=Path)
    parser.add_argument("--heldout-payload", type=Path,
                        help="Optional authorized local full Held-out JSONL; read-only, never copied.")
    parser.add_argument("--output", type=Path, default=ROOT / "results/member_a_engineering_closeout_audit_20261205.json")
    args = parser.parse_args(argv)
    result = audit(args.repo, args.ppnl_root, args.heldout_payload)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
