"""Run the locked V6 pipeline after verifying local data and weight identities.

The paths can be overridden for another machine, but every override must still
match the SHA-256 pinned in ``pipeline_v6_posthoc_locked.json``. This runner
never downloads weights and preserves the V6 post-hoc-exposed-Test label.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
POINTER_RE = re.compile(
    rb"\Aversion https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n\Z"
)
LOCKED_CHECKPOINT_SHA256 = {
    "generation": "bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9",
    "verification": "70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2",
    "repair": "aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea",
}
LOCKED_INPUT_SHA256 = {
    "smoke": "3d143c9e07f1d680f7ae343c174f43dbaee4de1cb88670b5a5b7fd62fb047d82",
    "dev": "3d143c9e07f1d680f7ae343c174f43dbaee4de1cb88670b5a5b7fd62fb047d82",
    "id": "283bde1bc2cdb1005f32a1929607e1f7051ff56fc61e9d0dabeab0d26e6734c8",
    "ood": "3c44fc60da1c8fae58294e958d5dcb1abde81a307196d9dae537720ab38d068d",
    "generation": "295145cf0c082b8e34cefde5d3b272cdcfefbc3335ee6380e326c183f0176f72",
}
LOCKED_DECODING = {
    "do_sample": False,
    "num_beams": 1,
    "generator_max_new_tokens": 128,
    "verifier_max_new_tokens": 128,
    "repair_max_new_tokens": 128,
    "repair_num_beams": 4,
    "repair_prompt_protocol": "resume_trace_v1",
    "repair_output_format": "trace_only",
}


def _locked_executor_threshold() -> float:
    source = (ROOT / "src/models/text_verifier_v9.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "COORDINATE_THRESHOLD"
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("TextVerifierV9 coordinate threshold is not declared")


def validate_locked_config(config: dict) -> None:
    """Fail closed if a supposedly locked V6 model/data/decoding identity drifts."""
    expected_top = {
        "protocol_id": "project6-v9-v9-v6-posthoc-20261201",
        "status": "locked",
        "evaluation_status": "posthoc_exposed_test",
        "dataset_freeze_id": "project6-6x6-seed42-20261116",
        "seed": 42,
        "primary_model": {"family": "google/flan-t5-base"},
        "training_examples": {"generation": 2000, "verification": 1000, "repair": 1000},
        "dev_examples": {"generation": 100, "verification": 50, "repair": 50},
        "test_examples": {"id": 162, "ood": 162},
        "epochs": {"generation": 3, "verification": 3, "repair": 3},
        "decoding": LOCKED_DECODING,
        "conditions": ["direct", "self_feedback", "executor_feedback", "no_feedback"],
    }
    for key, expected in expected_top.items():
        if config.get(key) != expected:
            raise ValueError(f"V6 locked config drift in {key}")
    revision = "7bcac572ce56db69c1ea7c8af255c5d7c9672fc2"
    for task, expected_sha in LOCKED_CHECKPOINT_SHA256.items():
        model = config["task_models"][task]
        if (
            model.get("checkpoint_sha256") != expected_sha
            or model.get("revision") != revision
            or model.get("base_model_family") != "google/flan-t5-base"
        ):
            raise ValueError(f"V6 {task} model identity differs from locked protocol")
    no_feedback = config["no_feedback_repair"]
    if (
        no_feedback.get("checkpoint_sha256")
        != "fc43ee9d18fb9e63c7874c1f7dbb29f7a2ae2b8a7bff7816af4c015954f48d46"
        or no_feedback.get("revision") != revision
        or no_feedback.get("output_format") != "trace_only"
        or no_feedback.get("prompt_protocol") != "feedback_localized_v1"
    ):
        raise ValueError("V6 no-feedback baseline identity/settings differ from locked protocol")
    for stage, expected_sha in LOCKED_INPUT_SHA256.items():
        if config["inputs"][stage].get("sha256") != expected_sha:
            raise ValueError(f"V6 {stage} data identity differs from locked protocol")
    if (
        config["text_verifier_v9"].get("movement_head_sha256")
        != "73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35"
        or config["text_verifier_v9"].get("base_flan_sha256")
        != "1dfb70afdcedceb9f9fae2f9b68e004ad934361fb35b9b2bd50b45ea90790fc8"
        or config["text_verifier_v9"].get("coordinate_threshold")
        != _locked_executor_threshold()
    ):
        raise ValueError("TextVerifierV9 movement/base/coordinate lock differs")


def resolve_path(value: str | Path, root: Path = ROOT) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file_hash(path: Path, expected: str, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label} file is missing: {path}")
    with path.open("rb") as stream:
        prefix = stream.read(512)
    pointer = POINTER_RE.fullmatch(prefix)
    if pointer:
        pointer_sha = pointer.group(1).decode("ascii")
        if pointer_sha != expected:
            raise ValueError(
                f"{label} Git LFS pointer SHA-256 {pointer_sha} differs from locked {expected}"
            )
        raise RuntimeError(
            f"{label} is only a Git LFS pointer at {path}; install/materialize the "
            "locked LFS object before inference"
        )
    actual = sha256_file(path)
    if actual != expected:
        raise ValueError(
            f"{label} SHA-256 mismatch at {path}: expected {expected}, got {actual}"
        )


def verify_checkpoint(
    checkpoint: Path,
    expected_sha256: str,
    label: str,
    *,
    extra_files: dict[str, str] | None = None,
) -> None:
    if not checkpoint.is_dir():
        raise FileNotFoundError(f"{label} checkpoint directory is missing: {checkpoint}")
    verify_file_hash(checkpoint / "model.safetensors", expected_sha256, label)
    for filename, expected in (extra_files or {}).items():
        verify_file_hash(checkpoint / filename, expected, f"{label} {filename}")


def _path_override(value: str | None, configured: str, root: Path = ROOT) -> Path:
    return resolve_path(value if value is not None else configured, root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("smoke", "dev", "id", "ood", "generation"), required=True
    )
    parser.add_argument(
        "--config", type=Path, default=ROOT / "configs/pipeline_v6_posthoc_locked.json"
    )
    parser.add_argument("--data", type=Path, help="Path override; SHA-256 must remain locked.")
    parser.add_argument("--output-root", type=Path, default=ROOT / "results")
    parser.add_argument("--generator-checkpoint", type=Path)
    parser.add_argument("--verifier-checkpoint", type=Path)
    parser.add_argument("--verifier-base-checkpoint", type=Path)
    parser.add_argument("--repair-checkpoint", type=Path)
    parser.add_argument("--no-feedback-repair-checkpoint", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--feedback-smoke", action="store_true",
                      help="Exercise learned and Executor feedback on three Dev rows.")
    mode.add_argument(
        "--executor-only", action="store_true",
        help="Run the selected Executor-feedback branch without historical baselines.",
    )
    parser.add_argument("--device", default="cuda:0")
    args = parser.parse_args(argv)
    if args.feedback_smoke and args.stage != "smoke":
        parser.error("--feedback-smoke requires --stage smoke")
    if (args.executor_only or args.feedback_smoke) and args.no_feedback_repair_checkpoint is not None:
        parser.error("--no-feedback-repair-checkpoint is only used by the archived comparison")

    config_path = resolve_path(args.config)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_locked_config(config)

    stage = args.stage
    input_spec = config["inputs"][stage]
    data_path = _path_override(args.data, input_spec["path"])
    verify_file_hash(data_path, input_spec["sha256"], f"{stage} input data")

    model_spec = config["task_models"]
    checkpoints = {
        "generation": _path_override(
            args.generator_checkpoint, model_spec["generation"]["checkpoint"]
        ),
        "verification": _path_override(
            args.verifier_checkpoint, model_spec["verification"]["checkpoint"]
        ),
        "repair": _path_override(args.repair_checkpoint, model_spec["repair"]["checkpoint"]),
    }
    for task, checkpoint in checkpoints.items():
        verify_checkpoint(
            checkpoint,
            model_spec[task]["checkpoint_sha256"],
            f"{task} checkpoint",
            extra_files=(
                {"step_head.safetensors": config["text_verifier_v9"]["movement_head_sha256"]}
                if task == "verification"
                else None
            ),
        )

    base_checkpoint = _path_override(
        args.verifier_base_checkpoint, config["text_verifier_v9"]["base_checkpoint"]
    )
    verify_checkpoint(
        base_checkpoint,
        config["text_verifier_v9"]["base_flan_sha256"],
        "Flan-T5 base checkpoint",
    )
    baseline_args = []
    if args.feedback_smoke:
        conditions = ["direct", "self_feedback", "executor_feedback"]
    elif args.executor_only:
        conditions = ["executor_feedback"]
    else:
        conditions = config["conditions"]
    if "no_feedback" in conditions:
        no_feedback_spec = config["no_feedback_repair"]
        no_feedback_checkpoint = _path_override(
            args.no_feedback_repair_checkpoint, no_feedback_spec["checkpoint"]
        )
        verify_checkpoint(
            no_feedback_checkpoint,
            no_feedback_spec["checkpoint_sha256"],
            "no-feedback Repair checkpoint",
        )
        baseline_args = [
            "--no-feedback-repair-checkpoint", str(no_feedback_checkpoint),
            "--no-feedback-repair-output-format", no_feedback_spec["output_format"],
            "--no-feedback-repair-prompt-protocol", no_feedback_spec["prompt_protocol"],
        ]

    output_root = resolve_path(args.output_root)
    variant = "feedback" if args.feedback_smoke else "executor" if args.executor_only else "live"
    output = output_root / f"pipeline_v6_{variant}_{stage}"
    if output.exists():
        raise FileExistsError(f"refusing to overwrite existing output: {output}")
    protocol_config = config_path
    split = "dev" if stage in ("smoke", "dev") else "test"
    command = [
        sys.executable,
        str(ROOT / "scripts/run_full_pipeline.py"),
        "--data",
        str(data_path),
        "--output",
        str(output),
        "--split",
        split,
        "--generator-checkpoint",
        str(checkpoints["generation"]),
        "--verifier-mode",
        "text_v9",
        "--verifier-base-checkpoint",
        str(base_checkpoint),
        "--verifier-checkpoint",
        str(checkpoints["verification"]),
        "--repair-checkpoint",
        str(checkpoints["repair"]),
        "--repair-output-format",
        config["decoding"]["repair_output_format"],
        "--repair-prompt-protocol",
        config["decoding"]["repair_prompt_protocol"],
        "--repair-num-beams",
        str(config["decoding"]["repair_num_beams"]),
        "--generator-max-new-tokens",
        str(config["decoding"]["generator_max_new_tokens"]),
        "--verifier-max-new-tokens",
        str(config["decoding"]["verifier_max_new_tokens"]),
        "--repair-max-new-tokens",
        str(config["decoding"]["repair_max_new_tokens"]),
        *baseline_args,
        "--conditions",
        *conditions,
        "--device",
        args.device,
    ]
    if stage == "smoke":
        command += ["--limit", "3"]
    if split == "test":
        command += [
            "--confirm-frozen-test",
            "--posthoc-test",
            "--protocol-config",
            str(protocol_config),
        ]
    if stage in ("id", "ood"):
        command += [
            "--candidate-source",
            "dataset",
            "--candidate-condition",
            "id_single_error" if stage == "id" else "ood_double_error",
        ]
    print(json.dumps({"stage": stage, "data": str(data_path), "output": str(output),
                      "evaluation_status": config["evaluation_status"],
                      "command": command}, indent=2))
    subprocess.run(command, cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
