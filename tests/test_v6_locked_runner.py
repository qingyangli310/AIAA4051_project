from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from scripts.run_v6_locked_evaluation import (
    ROOT,
    main,
    resolve_path,
    validate_locked_config,
    verify_checkpoint,
    verify_file_hash,
)
from scripts.audit_checkpoint_lfs import audit as audit_lfs
from scripts import run_v6_locked_evaluation


CONFIG_PATH = ROOT / "configs/pipeline_v6_posthoc_locked.json"


@pytest.mark.parametrize(("flag", "conditions"), [
    ("--executor-only", ["executor_feedback"]),
    ("--feedback-smoke", ["direct", "self_feedback", "executor_feedback"]),
])
def test_smoke_verifies_selected_model_weights(monkeypatch, tmp_path, flag, conditions):
    verified = []
    commands = []
    monkeypatch.setattr(run_v6_locked_evaluation, "verify_checkpoint",
                        lambda path, digest, label, **kwargs: verified.append(label))
    monkeypatch.setattr(run_v6_locked_evaluation.subprocess, "run",
                        lambda command, **kwargs: commands.append(command))

    assert main(["--stage", "smoke", flag, "--output-root", str(tmp_path)]) == 0

    assert verified == ["generation checkpoint", "verification checkpoint",
                        "repair checkpoint", "Flan-T5 base checkpoint"]
    command, = commands
    assert command[command.index("--conditions") + 1:command.index("--device")] == conditions
    assert "--no-feedback-repair-checkpoint" not in command
    assert command[command.index("--limit") + 1] == "3"
    assert "--confirm-frozen-test" not in command


def test_v6_locked_config_preserves_protocol_and_uses_portable_paths():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert config["protocol_id"] == "project6-v9-v9-v6-posthoc-20261201"
    assert config["status"] == "locked"
    assert config["evaluation_status"] == "posthoc_exposed_test"
    assert config["seed"] == 42
    validate_locked_config(config)
    for task in ("generation", "verification", "repair"):
        model = config["task_models"][task]
        assert not Path(model["checkpoint"]).is_absolute()
        assert len(model["checkpoint_sha256"]) == 64
        assert model["revision"] == "7bcac572ce56db69c1ea7c8af255c5d7c9672fc2"
    assert config["task_models"]["generation"]["checkpoint_sha256"] == (
        "bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9"
    )
    assert config["task_models"]["verification"]["checkpoint_sha256"] == (
        "70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2"
    )
    assert config["task_models"]["repair"]["checkpoint_sha256"] == (
        "aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea"
    )
    assert config["no_feedback_repair"]["checkpoint_sha256"] == (
        "fc43ee9d18fb9e63c7874c1f7dbb29f7a2ae2b8a7bff7816af4c015954f48d46"
    )
    assert config["decoding"] == {
        "do_sample": False,
        "num_beams": 1,
        "generator_max_new_tokens": 128,
        "verifier_max_new_tokens": 128,
        "repair_max_new_tokens": 128,
        "repair_num_beams": 4,
        "repair_prompt_protocol": "resume_trace_v1",
        "repair_output_format": "trace_only",
    }


def test_v6_runner_rejects_locked_checkpoint_identity_drift():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    config["task_models"]["repair"]["checkpoint_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="repair model identity"):
        validate_locked_config(config)


def test_v6_input_paths_and_hashes_match_checked_in_data():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    for stage, spec in config["inputs"].items():
        verify_file_hash(resolve_path(spec["path"]), spec["sha256"], stage)


@pytest.mark.parametrize(
    ("stage", "condition"),
    (("id", "id_single_error"), ("ood", "ood_double_error")),
)
def test_archived_v6_candidate_results_keep_posthoc_status(stage, condition):
    report = json.loads(
        (ROOT / f"results/pipeline_v6_live_{stage}/report.json").read_text(
            encoding="utf-8"
        )
    )
    assert report["status"] == "complete"
    assert report["scope"] == "test"
    assert report["formal_test"] is False
    assert report["posthoc_exposed_test"] is True
    assert report["candidate_source"] == "dataset"
    assert report["candidate_condition"] == condition
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert report["data_sha256"] == config["inputs"][stage]["sha256"]
    assert report["summary"]["input_rows"] == 162
    assert report["summary"]["completed_rows"] == 162
    assert report["summary"]["error_rows"] == 0
    assert report["summary"]["conditions"]["direct"]["metrics"]["counts"]["success"] == [0, 162]
    expected_successes = {
        "id": {"self_feedback": 139, "executor_feedback": 148, "no_feedback": 98},
        "ood": {"self_feedback": 146, "executor_feedback": 152, "no_feedback": 84},
    }
    for name, successes in expected_successes[stage].items():
        assert report["summary"]["conditions"][name]["metrics"]["counts"]["success"] == [successes, 162]


def test_archived_v6_generator_result_is_separate_posthoc_run():
    report = json.loads(
        (ROOT / "results/pipeline_v6_live_generation/report.json").read_text(
            encoding="utf-8"
        )
    )
    assert report["posthoc_exposed_test"] is True
    assert report["formal_test"] is False
    assert report["candidate_source"] == "generator"
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    assert report["data_sha256"] == config["inputs"]["generation"]["sha256"]
    assert report["summary"]["conditions"]["direct"]["metrics"]["counts"]["success"] == [123, 162]
    assert report["summary"]["conditions"]["self_feedback"]["metrics"]["counts"]["success"] == [147, 162]
    assert report["summary"]["conditions"]["executor_feedback"]["metrics"]["counts"]["success"] == [153, 162]
    assert report["summary"]["conditions"]["no_feedback"]["metrics"]["counts"]["success"] == [123, 162]


def test_path_override_resolves_without_changing_project_root(tmp_path: Path):
    file_path = tmp_path / "input.jsonl"
    file_path.write_text("{}\n", encoding="utf-8")
    assert resolve_path(file_path) == file_path.resolve()


def test_verify_file_hash_accepts_exact_bytes_and_rejects_mismatch(tmp_path: Path):
    data = b"checkpoint bytes"
    path = tmp_path / "model.safetensors"
    path.write_bytes(data)
    expected = hashlib.sha256(data).hexdigest()
    verify_file_hash(path, expected, "test")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_file_hash(path, "0" * 64, "test")


def test_checkpoint_pointer_is_not_mistaken_for_downloaded_weights(tmp_path: Path):
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    oid = "a" * 64
    (checkpoint / "model.safetensors").write_text(
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{oid}\nsize 123\n",
        encoding="ascii",
    )
    with pytest.raises(RuntimeError, match="only a Git LFS pointer"):
        verify_checkpoint(checkpoint, oid, "test checkpoint")


def test_checkpoint_lfs_pointer_oid_mismatch_is_explicit(tmp_path: Path):
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    (checkpoint / "model.safetensors").write_text(
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{'a' * 64}\nsize 123\n",
        encoding="ascii",
    )
    with pytest.raises(ValueError, match="pointer SHA-256"):
        verify_checkpoint(checkpoint, "b" * 64, "test checkpoint")


def test_checkpoint_lfs_audit_reports_locked_pointers_without_claiming_weights_exist(tmp_path):
    config = tmp_path / "configs" / CONFIG_PATH.name
    config.parent.mkdir()
    config.write_bytes(CONFIG_PATH.read_bytes())
    checkpoint = json.loads(config.read_text())["task_models"]["generation"]
    weight = tmp_path / checkpoint["checkpoint"] / "model.safetensors"
    weight.parent.mkdir(parents=True)
    weight.write_text(
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{checkpoint['checkpoint_sha256']}\nsize 123\n",
        encoding="ascii",
    )
    report = audit_lfs(root=tmp_path)
    generator = next(a for a in report["artifacts"] if a["label"] == "Generator v9 model")
    assert generator["working_tree_state"] == "lfs_pointer_matches"
    assert generator["runtime_ready"] is False
    assert report["actual_weight_files_runtime_ready"] == 0
