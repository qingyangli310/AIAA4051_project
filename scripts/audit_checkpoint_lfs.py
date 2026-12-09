"""Read-only audit of locked checkpoint hashes and materialized Git LFS weights."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
POINTER_RE = re.compile(
    rb"\Aversion https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n\Z"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def common_git_dir(root: Path = ROOT) -> Path | None:
    try:
        value = subprocess.check_output(
            ["git", "rev-parse", "--git-common-dir"], cwd=root, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    path = Path(value)
    return (root / path).resolve() if not path.is_absolute() else path.resolve()


def inspect_artifact(
    label: str,
    relative_path: str,
    expected_sha256: str,
    *,
    root: Path = ROOT,
    git_common: Path | None = None,
) -> dict:
    path = root / relative_path
    result = {
        "label": label,
        "path": relative_path,
        "expected_sha256": expected_sha256,
        "working_tree_state": "missing",
        "pointer_sha256": None,
        "pointer_size_bytes": None,
        "working_tree_sha256": None,
        "lfs_object_present": False,
        "lfs_object_sha256": None,
        "hash_matches": False,
    }
    if path.is_file():
        with path.open("rb") as stream:
            prefix = stream.read(512)
        pointer = POINTER_RE.fullmatch(prefix)
        if pointer:
            pointer_sha = pointer.group(1).decode("ascii")
            result.update(
                working_tree_state=(
                    "lfs_pointer_matches" if pointer_sha == expected_sha256
                    else "lfs_pointer_mismatch"
                ),
                pointer_sha256=pointer_sha,
                pointer_size_bytes=int(pointer.group(2)),
                hash_matches=pointer_sha == expected_sha256,
            )
        else:
            actual = sha256_file(path)
            result.update(
                working_tree_state=("materialized_hash_matches"
                                    if actual == expected_sha256 else "materialized_hash_mismatch"),
                working_tree_sha256=actual,
                hash_matches=actual == expected_sha256,
            )

    if git_common is not None:
        oid_path = git_common / "lfs/objects" / expected_sha256[:2] / expected_sha256[2:4] / expected_sha256
        if oid_path.is_file():
            actual = sha256_file(oid_path)
            result.update(
                lfs_object_present=True,
                lfs_object_sha256=actual,
                lfs_object_hash_matches=actual == expected_sha256,
            )
    if result["working_tree_state"] == "lfs_pointer_matches":
        result["runtime_ready"] = False
        result["status"] = (
            "object_cached_but_not_materialized"
            if result["lfs_object_present"] and result.get("lfs_object_hash_matches")
            else "pointer_only_lfs_object_missing"
        )
    else:
        result["runtime_ready"] = result["working_tree_state"] == "materialized_hash_matches"
        result["status"] = result["working_tree_state"]
    return result


def audit(root: Path = ROOT) -> dict:
    config = json.loads(
        (root / "configs/pipeline_v6_posthoc_locked.json").read_text(encoding="utf-8")
    )
    common = common_git_dir(root)
    checkpoint_file = lambda entry: str(Path(entry["checkpoint"]) / "model.safetensors")
    base_path = Path(config["text_verifier_v9"]["base_checkpoint"])
    if base_path.suffix != ".safetensors":
        base_path /= "model.safetensors"
    specs = [
        ("Generator v9 model", checkpoint_file(config["task_models"]["generation"]),
         config["task_models"]["generation"]["checkpoint_sha256"]),
        ("Verifier v7 model", checkpoint_file(config["task_models"]["verification"]),
         config["task_models"]["verification"]["checkpoint_sha256"]),
        ("Verifier v7 movement head", "artifacts/verifier_v7/checkpoint-best/step_head.safetensors",
         config["text_verifier_v9"]["movement_head_sha256"]),
        ("Repair v6 model", checkpoint_file(config["task_models"]["repair"]),
         config["task_models"]["repair"]["checkpoint_sha256"]),
        ("Flan-T5 base model", str(base_path),
         config["text_verifier_v9"]["base_flan_sha256"]),
        ("V4 no-feedback Repair baseline", checkpoint_file(config["no_feedback_repair"]),
         config["no_feedback_repair"]["checkpoint_sha256"]),
        ("V4 Verification trace v1 model",
         "artifacts/verification_trace_v1/checkpoint-final/model.safetensors",
         "c125484941f4744540cfd250ade8ca1d921f0efb8d6a88fa22a03cc083a474f1"),
    ]
    artifacts = [
        inspect_artifact(name, filename, expected, root=root, git_common=common)
        for name, filename, expected in specs
    ]
    return {
        "protocol_id": config["protocol_id"],
        "evaluation_status": config["evaluation_status"],
        "git_lfs_cli_available": subprocess.run(
            ["git", "lfs", "version"], cwd=root, capture_output=True, text=True
        ).returncode == 0,
        "actual_weight_files_runtime_ready": sum(a["runtime_ready"] for a in artifacts),
        "artifacts": artifacts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional path for audit JSON.")
    args = parser.parse_args(argv)
    report = audit()
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
