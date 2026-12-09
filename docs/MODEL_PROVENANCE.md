# Model, checkpoint, data, and hardware provenance

本次整合后 Flan-T5-base 权重路径已有匹配的 LFS 指针及 tokenizer。当前七项权重审计中六项为匹配指针，实际可加载文件仍为零。B 的 909760 输入缺项见 [B 交接](member_b_v9_handoff/README.md)，C 的独立 V6 baseline 证据见 [整合审计](FINAL_INTEGRATION_AUDIT.md)。


The rows below distinguish the formal V4 model lineup from the later V6
post-hoc run. They summarize repository records; they do not imply that the
weights are available in this checkout.

## Model and protocol lineage

| Stage / role | Repository evidence | How to interpret it |
|---|---|---|
| Initial Part 1 baseline | [`configs/base.yaml`](../configs/base.yaml) pins `google-t5/t5-small` revision `df1b051c49625cf57a3d0d8d3863ed4d13564fe4` and `facebook/bart-base` revision `aadd2ab0ae0c8268c7c9693540e9904811f36177`. The reported CUDA run is [`part1_cuda_20261117.md`](../results/part1_cuda_20261117.md): seed 42, three epochs, greedy decoding, RTX A6000. | These are the historical T5-small/BART-base Generation baseline. They are not Flan-T5 checkpoints. The report records test outcomes T5 0/162 and BART 2/162, with BART selection based on Dev. Checkpoint file SHA-256 values are **UNVERIFIED** in the repository. |
| Later final pipeline configuration | [`configs/final_pipeline_v4_locked.yaml`](../configs/final_pipeline_v4_locked.yaml) locks Flan-T5-base revision `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`; Generator 2,000, Verifier 1,000, Repair 1,000 Train examples (4,000 total), Dev 100/50/50 (200 total), seed 42, three epochs. | This is a later pipeline configuration, distinct from the original two-model baseline. It must not be described as a controlled T5-small/BART-base versus Flan-T5 comparison: model lineup, task coverage and training allocations differ. The repository contains the locked config and run records; a separate written approval artifact for changing the original baseline is **UNVERIFIED**. |
| Generator v9 | Flan-T5-base, checkpoint SHA in Formal V4 table below; run source is [`generation_trace_v9`](../artifacts/generation_trace_v9/README.md). | This is a later Development-selected Generator. Its HPC training record (H100 80GB, PyTorch 2.9.1+cu128) is a training environment record and must not be carried over to the later CPU Verifier v9 inference. |
| Verification Trace v1 | Flan-T5-base initialized from Generator v9; checkpoint, data and missing hardware fields are in Formal V4 table below. | Learned sequence-trace Verification model used in the earlier frozen V4 condition. Keep it distinct from the later Text Verifier v9 output. |
| Text Verifier v9 | Text-format verifier rerun using the recorded v7 movement encoder/head and original Flan-T5 base; details are in [the V9 runbook](VERIFIER_TEXT_V9_RUNBOOK.md) and V6 table below. | The frozen V9 comparison is an inference-time verifier substitution with Repair v4 and candidates held fixed. The V9 evaluation report records CPU inference with PyTorch 2.6.0 and Transformers 4.57.6. This does not establish the hardware/software used to train its component checkpoints. |
| Executor-feedback Repair v4 / Independent no-feedback Repair v4 | Separate checkpoint and data provenance in Formal V4 table below. | These are separately trained checkpoints and experimental conditions. “No-feedback” does not mean hiding a field from the feedback Repair checkpoint; it refers to the independently trained baseline. Neither condition is the V9-vs-Trace paired estimand. |
| Resume Trace Repair v6 | Checkpoint and training provenance in V6 table below; detailed evaluation environment in [`REPAIR_V6_RUNBOOK.md`](REPAIR_V6_RUNBOOK.md). | V6 is a later post-hoc model line. Its A6000 report refers to inference only and does not establish its training GPU. It is not pooled with formal V4. |

The v4 configuration is the repository's later locked end-to-end pipeline
protocol; the initial Part 1 baseline is a historical, separate comparison.
The surviving documentation does not prove that every protocol transition
was formally approved by the project owner. This provenance note records the
configuration difference without changing either the frozen data or the
protocol files.

## Formal V4 lineup

| Role | Checkpoint identity | Training configuration and data | Hardware / availability |
|---|---|---|---|
| Generator v9 | Flan-T5-base, revision `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`; SHA-256 `bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9` | Train 2,000 / Dev 100; seed 42; 3 epochs; AdamW, lr `3e-4`, batch 8, bf16. Transformed input SHA: Train `8b2758f62818575c524031dca6754e2300eb1accaf71abbffddf5e0dbd014e9a`, Dev `3d143c9e07f1d680f7ae343c174f43dbaee4de1cb88670b5a5b7fd62fb047d82`. | NVIDIA H100 80GB HBM3, PyTorch 2.9.1+cu128, Transformers 4.57.6. Model file is a matching LFS pointer; actual weight object is absent locally. |
| Verification trace v1 | Flan-T5-base, revision `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`; SHA-256 `c125484941f4744540cfd250ade8ca1d921f0efb8d6a88fa22a03cc083a474f1` | Train 1,000 / Dev 50; seed 42; 3 epochs; AdamW, lr `2e-4`, batch 1, accumulation 4, bf16, gradient checkpointing. Data SHA: Train `8637b26069579c5946b21762edc76f64648a1703ec78a8df0065efef4fe46997`, Dev `29411101876b3a257e3456aff393d14011bd6473132e2a70b2aa4dff0bbf2ecc`. Initialized from Generator v9. | Run report says CUDA but does not identify GPU model or PyTorch build. Matching LFS pointer is present; actual object is absent locally. |
| Executor-feedback Repair v4 | Flan-T5-base; SHA-256 `827e8233061be5fb087431fcf2b90642244710be3f0b96a3ad65f4339a8557c3` | 500 feedback Train views / 50 unique Dev candidates; seed 42; 3 epochs. Training data SHA `62d9258f535c533a317bece798b31c7cd3e5d5d3dec916ed59850267eefa5f9c`; Dev SHA `82c53078a95b94780d635353e3079ca9acc8a87ea2024425cec2c18f1e4edd31`. The repository records the full model hyperparameters incompletely. | Historical README says CUDA host, but GPU model, software build, and a local weight object are unavailable. Do not infer these from later inference runs. |
| Independent no-feedback Repair v4 | Flan-T5-base; SHA-256 `fc43ee9d18fb9e63c7874c1f7dbb29f7a2ae2b8a7bff7816af4c015954f48d46` | 500 Train / 50 Dev; seed 42; 3 epochs; AdamW, lr `2e-4`, batch 4, bf16. Train SHA `2ef31acef6407779ab9a0348ab1816007ea5acca6bb771a1cd2dce6ebd39ac03`; Dev SHA `c5b6d1f0496a06ae700e3ff3f98fcd063d6aef7e3b6e3dfa1728f46b429bdd9e`. | Run report says CUDA but does not identify GPU model or PyTorch build. Checkpoint files are external and not present locally. |

## V6 post-hoc lineup

| Role | Checkpoint identity | Training configuration and data | Hardware / availability |
|---|---|---|---|
| Generator v9 | Same checkpoint and SHA as the V4 row above. | Same 2,000/100 training and Dev records. | Matching LFS pointer only in this checkout. |
| TextVerifierV9 / movement v7 | Encoder SHA-256 `70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2`; movement head SHA-256 `73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35`; base Flan-T5 SHA-256 `1dfb70afdcedceb9f9fae2f9b68e004ad934361fb35b9b2bd50b45ea90790fc8`. | Train 1,000 / Dev 50; seed 42; 3 epochs; AdamW, lr `2e-4`, batch 4, inverse-square-root label weights, pair loss weight 0.5; selected epoch 2. Train SHA `5342ace986f44a589e518cd8893febb82b1050e3fb7fc9ab1e4e29b5ec4e1bfd`; Dev SHA `24bdb1f3f4b26849aea5fa61313c3f07774471f09ce22154d9d43165ed45d07e`. Initialized from Generator v9. | NVIDIA H100 80GB HBM3, PyTorch 2.9.1+cu128, Transformers 4.57.6. Encoder and head are matching LFS pointers only; base model is external and absent locally. |
| Resume Trace Repair v6 | Flan-T5-base; SHA-256 `aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea`; initialized from Generator v9 SHA `bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9`. | Train 500 / 49 model-evaluated Dev rows (one additional Dev row is terminal and uses no model call); seed 42; 3 epochs; Adafactor, lr `5e-5`, batch 1, accumulation 4, bf16, gradient checkpointing. Train SHA `2969b9e6d82aad8857f021b702e09d62852689cdc612c6114cd703f0f2914415`; Dev SHA `9678792b8e71f12d1de0fd80dcda259439d0cbddc96423dc949d91cf58fbafc9`. | Report records CUDA but not the training GPU model or framework versions. The V6 evaluation report names an A6000 server for inference; that does not establish training hardware. Model file is a matching LFS pointer only. |
| Independent no-feedback Repair v4 | Same v4 baseline SHA and training data as above. | Separate baseline preserves its original no-feedback prompt. | External checkpoint absent locally. |

## Verification state in this checkout

The read-only [`scripts/audit_checkpoint_lfs.py`](../scripts/audit_checkpoint_lfs.py)
checks the expected SHA against
the pointer OID and looks for the object in the Git LFS object cache. At this
2026-12-05 audit, 0 of 7 inspected checkpoint artifacts is runtime-ready. The
Generator v9, Verifier v7 encoder/head, Repair v6, and Trace v1 pointers match
their locked OIDs, but their object files are absent; `git lfs` is not installed.
The Flan-T5 base model and the independent no-feedback v4 Repair checkpoint
are also absent. Therefore no local V6 model replay or weight-content SHA
verification was performed. The formal V4 result records remain archived and
were audited from their per-example output files; they were not regenerated.
Machine-readable findings are saved in
[`checkpoint_lfs_audit_20261205.json`](../results/checkpoint_lfs_audit_20261205.json).

## Requests for owners before final publication

The selected Repair V6 Resume weight file was verified by hashing the
materialized server checkpoint. Its hash matches the locked configuration
and the Git LFS pointer. The final Executor-feedback interface also passed a
three-row CUDA Dev smoke run, including one successful Repair call. The
[smoke record](../results/repair_v6_resume/executor_smoke_20261206.json)
identifies the verified runtime as NVIDIA RTX A6000, PyTorch 2.6.0+cu124,
CUDA runtime 12.4, and Transformers 4.57.6. The original training report and
training log contain no per-job environment snapshot, so those versions are
verified for this smoke run. The historical runbook records the same
environment for the December 1 work.

- **Member B:** confirm the V4 Verification checkpoint's original GPU model and
  PyTorch/Transformers versions, if available in the job log. Confirm that the
  `c125...` checkpoint pointer is the exact weight used by both V4 result runs.
- **Member C:** provide the V4 feedback Repair training hyperparameters and
  hardware/software record; provide the V6 Repair training GPU model and
  PyTorch/Transformers versions; and confirm the provenance/location of the
  V4 and V6 no-feedback baseline checkpoint objects.

Until these details are supplied, the missing fields remain explicitly
unverified and should not be filled from later runs.
