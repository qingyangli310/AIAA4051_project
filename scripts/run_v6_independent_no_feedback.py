"""Reproduce the historical independent Repair V6 no-feedback baseline."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_v6_locked_evaluation import sha256_file, verify_checkpoint, verify_file_hash
from src.data.candidate_source import load_candidate_records
from src.executor.executor import execute_plan
from src.model_adapters import TransformersTextGenerator
from src.models.output_parser import parse_trace
from src.models.prompts import grid_text
from src.part1.data import read_jsonl, write_jsonl

SOURCE = ROOT / "data/repair_feedback_localized_v4/no_feedback"
GENERATOR_SHA = "bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9"
TRAINING_FILES = {
    "train": (500, "7a3dc6f20de07a3e850ed7cee19c100db648e80049e96ac8f04312590f7c2a83"),
    "dev": (50, "f7f1146dcd6591e2ba595da0ebdbba75c169bdec67a01722c33543587b565a03"),
}
EVALUATIONS = {
    "dev100": (
        "results/generator_v9_verifier_text_v9_dev100/records.jsonl",
        "56257ce4a3ceb97c19418ea48706f8a364cb5d3817e1c219a1aa76de5a24b310",
        100, None,
    ),
    "id": (
        "data/part1/repair_id_test.jsonl",
        "283bde1bc2cdb1005f32a1929607e1f7051ff56fc61e9d0dabeab0d26e6734c8",
        162, "id_single_error",
    ),
    "ood": (
        "data/part1/repair_ood_test.jsonl",
        "3c44fc60da1c8fae58294e958d5dcb1abde81a307196d9dae537720ab38d068d",
        162, "ood_double_error",
    ),
}


def no_feedback_prompt(grid, candidate):
    return (
        "Task: repair the candidate path so that it reaches the goal.\n"
        "Coordinates and action steps are zero-based.\n"
        + grid_text(grid)
        + f"Candidate path: {', '.join(candidate)}\n"
        "Diagnosis: none\n"
        "Output exactly one Trace: line with the original start coordinate, then each "
        "action and its resulting coordinate. Use coordinates (row,col). Stop at the goal.\n"
        "Answer:"
    )


def prepare(source, output):
    output.mkdir(parents=True, exist_ok=False)
    for split, (count, digest) in TRAINING_FILES.items():
        filename = f"repair_{split}.jsonl"
        rows = read_jsonl(source / filename)
        if len(rows) != count or any(
            row["feedback_source"] != "no_feedback" or row["verifier_feedback"] is not None
            for row in rows
        ):
            raise ValueError(f"Unexpected no-feedback rows in {filename}")
        rows.sort(key=lambda row: (
            row["base_sample_id"], row["environment_id"],
            json.dumps(row["candidate_plan"], separators=(",", ":")),
        ))
        for index, row in enumerate(rows):
            row.update(
                example_id=f"repair_v6_matched::{split}::{index:04d}::no_feedback",
                condition="matched_full_trace_v6",
                prompt_protocol="matched_full_trace_v6",
                output_format="trace_only",
                input_text=no_feedback_prompt(row["grid"], row["candidate_plan"]),
            )
        write_jsonl(output / filename, rows)
        verify_file_hash(output / filename, digest, f"{split} training data")


def train(generator, data, output):
    verify_checkpoint(generator, GENERATOR_SHA, "Generator v9 initialization")
    for split, (_, digest) in TRAINING_FILES.items():
        verify_file_hash(data / f"repair_{split}.jsonl", digest, f"{split} training data")
    subprocess.run([
        sys.executable, str(ROOT / "scripts/train_part1.py"),
        "--task", "repair", "--model", "flan-t5-base", "--model-path", str(generator),
        "--data-dir", str(data), "--output", str(output),
        "--epochs", "3", "--learning-rate", "0.00005", "--batch-size", "1",
        "--gradient-accumulation", "4", "--load-dtype", "bfloat16",
        "--gradient-checkpointing", "--optimizer", "adafactor", "--not-formal",
        "--experiment-label", "repair_v6_independent_no_feedback",
    ], check=True)


def evaluate(split, data, checkpoint, output, device):
    default_data, digest, count, condition = EVALUATIONS[split]
    data = data if data is not None else ROOT / default_data
    verify_file_hash(data, digest, f"{split} evaluation data")
    rows = load_candidate_records(data, condition=condition) if condition else read_jsonl(data)
    if len(rows) != count:
        raise ValueError(f"{split} requires {count} rows, got {len(rows)}")
    if output.exists():
        raise FileExistsError(output)
    weights = checkpoint / "model.safetensors"
    with weights.open("rb") as file:
        if file.read(64).startswith(b"version https://git-lfs.github.com/spec/"):
            raise ValueError("Materialize the checkpoint weights before evaluation")
    infer = TransformersTextGenerator(checkpoint, device=device)
    infer.repair_num_beams = 4
    records = []
    for row in rows:
        grid, candidate = row["grid"], row["candidate_plan"]
        initial = execute_plan(grid, candidate)
        repair = None
        final = initial
        if not initial["success"]:
            prompt = no_feedback_prompt(grid, candidate)
            raw = infer.repair_candidates(prompt, 128)[0]
            parsed = parse_trace(raw, grid)
            plan = parsed["plan"] if parsed["parse_success"] else []
            repair = {"prompt": prompt, "raw_output": raw, "repaired_plan": plan,
                      "parse_success": parsed["parse_success"]}
            final = execute_plan(grid, plan)
        records.append({
            "base_sample_id": row["base_sample_id"], "candidate_plan": candidate,
            "candidate_executor": initial, "repair": repair, "final_result": final,
        })
    report = {
        "condition": "independent_v6_no_feedback", "split": condition or split,
        "posthoc_exposed_test": condition is not None,
        "data_sha256": digest, "checkpoint_sha256": sha256_file(weights),
        "repair_num_beams": infer.repair_num_beams, "examples": len(records),
        "direct_success": sum(row["candidate_executor"]["success"] for row in records),
        "success": sum(row["final_result"]["success"] for row in records),
        "repair_attempts": sum(row["repair"] is not None for row in records),
    }
    output.mkdir(parents=True, exist_ok=False)
    write_jsonl(output / "records.jsonl", records)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--source", type=Path, default=SOURCE)
    train_parser = commands.add_parser("train")
    train_parser.add_argument("--generator-checkpoint", type=Path, required=True)
    train_parser.add_argument("--data", type=Path, required=True)
    eval_parser = commands.add_parser("evaluate")
    eval_parser.add_argument("--split", choices=tuple(EVALUATIONS), required=True)
    eval_parser.add_argument("--checkpoint", type=Path, required=True)
    eval_parser.add_argument("--data", type=Path, help="Override the data location with the same bytes")
    eval_parser.add_argument("--device", default="cuda:0")
    for command in (prepare_parser, train_parser, eval_parser):
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source, args.output)
    elif args.command == "train":
        train(args.generator_checkpoint, args.data, args.output)
    else:
        evaluate(args.split, args.data, args.checkpoint, args.output, args.device)


if __name__ == "__main__":
    main()
