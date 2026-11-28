"""Evaluate the v9 Generator and text Verifier on the fixed 100-row Dev set."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.executor.executor import execute_plan
from src.models.output_parser import parse_trace, parse_verification
from src.part1.data import read_jsonl, verification_target
from src.part1.evaluate import score_verification

DATA = ROOT / "artifacts/generation_trace_v9/data/transformed_dev.jsonl"
ARCHIVE = ROOT / "results/generator_v9_verifier_text_v9_dev100/records.jsonl"
GENERATOR_SHA = "bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9"
MOVEMENT_SHA = "70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2"
MOVEMENT_HEAD_SHA = "73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_hash(path, expected):
    if sha256(path) != expected:
        raise ValueError(f"Unexpected weight SHA-256: {path}")


def summarize(generated, verified, archive):
    counts = Counter()
    for key in (
        "generator_parse_success", "generator_parse_failure", "generator_goal_success",
        "accepted_legal", "accepted_illegal", "rejected_legal", "rejected_illegal",
        "verifier_unresolved", "generator_raw_matches_archive", "generator_action_matches_archive",
        "verifier_output_matches_archive_on_same_candidate",
    ):
        counts[key] = 0
    scoring_rows, outputs, feedback = [], [], Counter()
    invalid_counts = Counter()
    verification_iter = iter(verified)
    for row in generated:
        old = archive[row["base_sample_id"]]
        same_plan = (row["generator_parse_success"] == old["generator_parse_success"]
                     and row["candidate_plan"] == old["candidate_plan"])
        counts["generator_raw_matches_archive"] += row["generator_raw_output"] == old["generator_raw_output"]
        counts["generator_action_matches_archive"] += same_plan
        if not row["generator_parse_success"]:
            counts["generator_parse_failure"] += 1
            row.update(routing="generation_parse_failure", verification=None, executor_label=None)
            continue

        counts["generator_parse_success"] += 1
        result = next(verification_iter)
        oracle = execute_plan(row["grid"], row["candidate_plan"])
        truth = oracle["success"]
        counts["generator_goal_success"] += truth
        counts["verifier_output_matches_archive_on_same_candidate"] += (
            same_plan and result["raw_output"] == old["verification"]["raw_output"])
        status = "verifier_unresolved"
        if result["parse_success"]:
            status = ("accepted" if result["valid"] else "rejected") + ("_legal" if truth else "_illegal")
        counts[status] += 1
        target = verification_target(oracle)
        row.update(routing=status, verification=result, executor_label=oracle, reference_verdict=target)
        scoring_rows.append({**row, "target_text": target})
        outputs.append(result["raw_output"])
        if not truth:
            reason = oracle["reason"]
            invalid_counts[reason] += 1
            feedback[reason] += (
                result["first_error_step"] == oracle["first_error_step"] and result["reason"] == reason)
    if next(verification_iter, None) is not None:
        raise ValueError("Received more verdicts than parsed candidates")
    return {
        "total": len(generated), "counts": dict(counts),
        "verification": score_verification(scoring_rows, outputs) if scoring_rows else None,
        "exact_feedback_per_reason": {
            reason: {"correct": feedback[reason], "total": count}
            for reason, count in sorted(invalid_counts.items())
        },
    }


def replay(rows, archive):
    generated, verified = [], []
    for row in rows:
        old = archive[row["base_sample_id"]]
        raw = old["generator_raw_output"]
        parsed = parse_trace(raw, row["grid"])
        plan = parsed["plan"] if parsed["parse_success"] else None
        generated.append(dict(base_sample_id=row["base_sample_id"], grid=row["grid"],
                              generator_raw_output=raw, generator_parse_success=parsed["parse_success"],
                              candidate_plan=plan))
        if parsed["parse_success"]:
            stored = old["verification"]
            verified.append({**parse_verification(stored["raw_output"], len(plan)), "trace": stored["trace"]})
    return generated, verified


def run_live(args, rows):
    import torch
    from src.model_adapters import Seq2SeqGeneratorAdapter, TransformersTextGenerator
    from src.models.text_verifier_v9 import TextVerifierV9

    check_hash(args.generator/"model.safetensors", GENERATOR_SHA)
    check_hash(args.movement/"model.safetensors", MOVEMENT_SHA)
    check_hash(args.movement/"step_head.safetensors", MOVEMENT_HEAD_SHA)
    if args.device == "cpu":
        torch.set_num_threads(4)
    generator = Seq2SeqGeneratorAdapter(TransformersTextGenerator(args.generator, device=args.device),
                                        output_format="trace_only", max_new_tokens=128)
    generated = []
    for i, row in enumerate(rows, 1):
        result = generator.generate(row["grid"])
        if result["prompt"] != row["input_text"]:
            raise ValueError(f"Unexpected Generator v9 prompt for {row['base_sample_id']}")
        generated.append(dict(base_sample_id=row["base_sample_id"], grid=row["grid"],
                              generator_raw_output=result["raw_output"], generator_parse_success=result["parse_success"],
                              candidate_plan=result["plan"] if result["parse_success"] else None))
        if i % 10 == 0 or i == len(rows):
            print(f"Generator completed {i}/{len(rows)}", flush=True)
    del generator
    if args.device.startswith("cuda"):
        torch.cuda.empty_cache()
    parsed = [(r["grid"], r["candidate_plan"]) for r in generated if r["generator_parse_success"]]
    if not parsed:
        return generated, []
    verifier = TextVerifierV9(args.base_flan, args.movement, device=args.device)
    return generated, verifier.verify_many(parsed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generator", type=Path)
    parser.add_argument("--base-flan", type=Path)
    parser.add_argument("--movement", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--limit", type=int, default=100, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--replay-archive", action="store_true", help="Score recorded outputs without loading models")
    args = parser.parse_args()
    if not args.replay_archive and any(p is None for p in (args.generator, args.base_flan, args.movement)):
        parser.error("Live mode requires --generator, --base-flan and --movement")
    rows = read_jsonl(DATA)
    archive = {row["base_sample_id"]: row for row in read_jsonl(ARCHIVE)}
    if len(rows) != 100 or len(archive) != 100 or any(
        archive.get(row["base_sample_id"], {}).get("grid") != row["grid"] for row in rows
    ):
        raise ValueError("Frozen Dev100 does not match the joint run archive")
    args.output.mkdir(parents=True, exist_ok=False)
    rows = rows[:args.limit]
    generated, verified = replay(rows, archive) if args.replay_archive else run_live(args, rows)
    report = summarize(generated, verified, archive)
    report["mode"] = "archive_replay" if args.replay_archive else "live_inference"
    report["dataset_sha256"] = sha256(DATA)
    if not args.replay_archive:
        from src.models.text_verifier_v9 import BASE_FLAN_SHA, COORDINATE_THRESHOLD
        report["protocol"] = {
            "generator_sha256": GENERATOR_SHA, "base_flan_sha256": BASE_FLAN_SHA,
            "movement_sha256": MOVEMENT_SHA, "movement_head_sha256": MOVEMENT_HEAD_SHA,
            "coordinate_threshold": COORDINATE_THRESHOLD,
            "max_new_tokens": 128, "num_beams": 1, "do_sample": False,
        }
    (args.output/"records.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in generated), encoding="utf-8")
    (args.output/"report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["counts"], indent=2))


if __name__ == "__main__":
    main()
