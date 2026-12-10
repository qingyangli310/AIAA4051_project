# Repair v6 resume-state experiments

Upstream is Generator v9 (weight SHA-256
`bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9`)
and **TextVerifierV9**, using v7 movement weights and the original Flan-T5
coordinate matcher. The team selected Executor-feedback with this Repair
checkpoint as the final pipeline. The frozen V4 protocol remains the
historical formal baseline, and the V6 frozen scores are post-hoc.

`resume_trace_v1` sets the start to the state before the verifier's reported
error, asks for a Generator-v9-format Trace from that state, and prepends the
original prefix outside the model. Invalid model-selected resume states are
reported rather than replaced with executor labels. A state already at the
goal needs no model call. No search or executor-based candidate selection is
performed during inference.

Build the same v4 candidates with suffix-only supervision:

```bash
python scripts/build_repair_v6_resume_data.py --output data/repair_v6_resume
```

The training view contains 500 examples. Dev contains 49 model examples and
one already-at-goal case handled deterministically. Together with the existing
500-example independent no-feedback baseline, the Repair budget is 1,000.
The construction retains the original Train/Dev environments and records
source hashes. Scores on the 49 suffix tasks must not be confused with full
Dev100 pipeline performance.

Train from Generator v9, with a maximum of three additional Repair passes:

```bash
python scripts/train_part1.py --task repair --model flan-t5-base \
  --model-path artifacts/generation_trace_v9/checkpoint-final \
  --data-dir data/repair_v6_resume --output results/repair_v6_resume \
  --epochs 3 --learning-rate 0.00005 --batch-size 1 \
  --gradient-accumulation 4 --load-dtype bfloat16 \
  --gradient-checkpointing --optimizer adafactor --not-formal \
  --experiment-label repair_v6_resume_dev_only
```

Replay frozen upstream outputs while inferring Repair live:

```bash
python scripts/evaluate_repair_v6.py --checkpoint CHECKPOINT --output RESULT_DIR
python scripts/evaluate_repair_v6.py --checkpoint CHECKPOINT --output BEAM_DIR \
  --beams 4 --avoid-known-error
```

The second command ranks beam outputs by model score and prefers a first
suffix action different from the reported collision/bounds action. It never
uses executor success to select the candidate. All beam strings are retained.
If no parseable candidate avoids the reported bad first action, the strict
adapter records `constraint_exhausted` and returns a failed repair rather than
emitting a known collision. This does not affect the measured correct-feedback
Dev100 results: no self/executor branch exhausted its candidates.

For live upstream inference, use the existing TextVerifierV9 runbook command
with `--repair-prompt-protocol resume_trace_v1 --repair-output-format trace_only`.
`--repair-num-beams 4` enables the same first-action preference. The v7
checkpoint and original Flan snapshot are still required for live Verify.

Formal Test has already been exposed. Do not choose v6 settings on it or
describe these Dev experiments as a new blind Test.

## CUDA results, 2026-12-01

The historical runbook records an A6000 server, PyTorch 2.6.0+cu124, and
Transformers 4.57.6 for the December 1 work. The original training report
records CUDA and a training time of 294.81 seconds. Starting weights matched
the frozen Generator SHA above.
Final bfloat16 weight SHA-256:
`aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea`.

| Repair | Self-feedback Dev100 | Executor-feedback Dev100 | Recovered collisions, self / executor |
|---|---:|---:|---:|
| Archived v4 | 75 | 78 | 11 / 12 |
| Untrained resume Generator pilot | 67 | 67 | 1 / 1 |
| v6 greedy | 82 | 83 | 16 / 17 |
| v6 beam4, top score only | 89 | 89 | see archived beam candidates |
| v6 beam4, first-action preference | 90 | 92 | 26 / 26 |

Beam4 top-only is a replay of the top candidate from the same CUDA beam run.
Production adapter selection was replayed against all archived beam results:
zero selected-plan mismatches. Self-feedback beam4 regresses two originally
successful candidates; executor feedback regresses zero. Remaining original
failures are eight obstacle collisions in each beam4 condition.

These are exploratory Dev results with archived upstream outputs, not a new
live three-model run or held-out claim. No new Test evaluation was performed.
The v7 movement weights are not present on this server, so archived
TextVerifierV9 outputs are used exactly as frozen. Live pipeline support is
implemented, but requires the original v7 checkpoint.

Strict beam4 rerun with shuffled feedback: self 90/100, executor 92/100,
shuffled 77/100. Feedback content changes on 32/34 failed candidates. Eight
shuffled diagnoses imply invalid resume coordinates and are rejected by the
input guard; these remain in the denominator as failures, with explicit error
records. Among the 24 changed-feedback candidates with admissible resume
states, correct feedback succeeds on 20/24 and shuffled on 10/24. This subset
is diagnostic and selected by shuffled-state admissibility, not an independent
randomized test. The top-line gap mixes diagnostic routing and neural outputs.
Final regression: 127 passed, 1 skipped.

The trained checkpoint reuses the fixed v4 collision-heavy candidates (390/500
collisions). It does not include the proposed 37 natural Generator Train
failures; adding those requires a new data hash and separate training run.

## Live frozen evaluation

### Independent V6 no-feedback baseline

Historical reproduction only. The current feedback pipeline has no dependency on this checkpoint. The summary and its hashes remain archived. Per-sample output and materialized weights were not verified in the December 10 closeout.

The final V6 report uses the independently trained **Repair v6 no-feedback**
checkpoint. Evaluate it with `scripts/run_v6_independent_no_feedback.py`.
The December 1 locked runner reproduces the archived pipeline with its original
V4 no-feedback checkpoint. See the [V6 results report](../results/REPAIR_V6_FULL_TEST.md).

The independent baseline runner reuses the frozen
no-feedback training candidates and regenerates the exact 500 Train and 50 Dev
rows. Training starts from the pinned Generator v9 checkpoint. At evaluation,
the Executor selects failed candidates and the model receives the grid and
candidate path, with `Diagnosis: none`. It generates a full trace from the
original start using four beams. The Executor scores the top model output.

From the repository root with the project CUDA requirements installed:

```bash
python scripts/run_v6_independent_no_feedback.py prepare \
  --output results/independent_v6_data
CUDA_VISIBLE_DEVICES=0 python scripts/run_v6_independent_no_feedback.py train \
  --generator-checkpoint artifacts/generation_trace_v9/checkpoint-final \
  --data results/independent_v6_data \
  --output results/independent_v6_training
for split in dev100 id ood; do
  python scripts/run_v6_independent_no_feedback.py evaluate \
    --split "$split" \
    --checkpoint results/independent_v6_training/checkpoint-final \
    --output "results/independent_v6_${split}"
done
```

Use a materialized Generator v9 checkpoint for training. To evaluate an
existing independent checkpoint, pass its directory to `--checkpoint`.
The runner checks input hashes and writes the checkpoint hash to each report.
The archived counts are 78/100 (Dev100), 122/162 (ID), and 122/162 (OOD).
ID and OOD use the previously exposed frozen candidates.

### Three-model Dev smoke

Use `--stage smoke --feedback-smoke` with the same five locked assets and a fresh output root. This runs Direct, Self-feedback and Executor-feedback on three Dev rows. The Self-feedback branch calls Text Verifier v9. The Executor-feedback branch uses Canonical Executor for diagnosis. See [weight acceptance and commands](WEIGHT_ACCEPTANCE_20261210.md).

### Final Executor-feedback smoke run

Run on the first three frozen **Dev** Generator inputs using the selected
checkpoints. The runner verifies weight and input hashes before inference.
TextVerifierV9 loads its pinned weights and the Executor supplies the
diagnosis for the selected branch. The historical comparison is still
available by omitting `--executor-only`.

```bash
python scripts/run_v6_locked_evaluation.py --stage smoke --executor-only \
  --generator-checkpoint /path/to/generator-v9 \
  --verifier-checkpoint /path/to/verifier-v7 \
  --verifier-base-checkpoint /path/to/flan-t5-base \
  --repair-checkpoint /path/to/repair-v6 \
  --output-root /path/to/new-results
```

The result directory is `pipeline_v6_executor_smoke`. This smoke command
requires the selected model weights and the Verifier base snapshot.
The [December 6 smoke record](../results/repair_v6_resume/executor_smoke_20261206.json)
records three completed rows and one successful Repair call.

### Archived V6 Resume evaluation

The V6 run completed on 2026-12-01 on the same frozen held-out ID/OOD candidate
files used by V4. Held-out environments are disjoint from Train and Dev.
The archived runner records `posthoc_exposed_test` for this reuse of the
frozen test files. The portable
runner resolves repository-relative defaults and accepts machine-specific
path overrides. It verifies each data and weight SHA-256 before starting and
refuses Git LFS pointer files. It never downloads weights or changes the
locked model/checkpoint identities, input hashes, decoding, or exposure label.

In this checkout, the Generator v9, Verifier v7 encoder/head, and Repair v6
files are matching LFS pointers only. The base Flan-T5 and no-feedback v4
checkpoints are also absent, and there is no Git LFS object cache. Therefore a
new live model run is unavailable here. The archived records and hashes can be
audited without inference. The default output paths already exist, and the
runner refuses to overwrite them.

```bash
python scripts/run_v6_locked_evaluation.py --help
python scripts/audit_checkpoint_lfs.py
```

If a future team member is explicitly authorized to replay V6, provide actual
materialized checkpoints at the pinned hashes and a new output directory. For
example, the following replays the V6 ID run on its frozen input file:

```bash
python scripts/run_v6_locked_evaluation.py --stage id \
  --generator-checkpoint /path/to/generator-v9 \
  --verifier-checkpoint /path/to/verifier-v7 \
  --verifier-base-checkpoint /path/to/flan-t5-base \
  --repair-checkpoint /path/to/repair-v6 \
  --no-feedback-repair-checkpoint /path/to/repair-v4-no-feedback \
  --output-root /path/to/new-results
```

Every override is checked against `configs/pipeline_v6_posthoc_locked.json`;
changing the path does not permit changing the file hash. ID/OOD replay uses
`--posthoc-test` internally and keeps that status in its output report.

ID and OOD evaluate the frozen corrupted candidates, each with 162 rows. The
generation stage evaluates actual Generator output on the 162 held-out grids,
with live TextVerifierV9 and Repair v6. The independent no-feedback v4 model
retains its own original prompt and output protocol. Dataset-mode direct
success measures corrupted input candidates, not Generator accuracy.
