# Member A engineering finalization handoff

## Scope and guardrails

Work was performed on an isolated branch based on the requested `main` baseline.
No Generator, Verifier, or Repair model code/configuration, checkpoint bytes,
frozen data, formal result records, or historical experiments were changed. No
model was trained or run against Held-out. The formal V4 records were only
read and re-executed through the deterministic CPU Executor for auditing.

## Changes

- Hardened Dataset Candidate loading and Pipeline entry checks. The complete
  source is checked for missing/duplicate `sample_id` and `base_sample_id`
  before applying `limit`; `environment_id` is checked against both the record
  Grid and the canonical dimensions/obstacle hash; the candidate Grid must
  match the runtime Grid; invalid dimensions, coordinates, obstacles, and
  action arrays fail explicitly.
- Restricted optimality scoring to declared `shortest_length` or
  `optimal_length` values that agree with BFS. `original_plan`, `target_plan`,
  and similar fields are not treated as proof of optimality. When no verified
  optimum is declared, the value remains unscored (`null`).
- Added read-only formal V4 record audit and per-sample paired exact McNemar
  analysis. Machine-readable outputs are
  [`final_pipeline_v4_paired_analysis.json`](../results/final_pipeline_v4_paired_analysis.json)
  and [`checkpoint_lfs_audit_20261205.json`](../results/checkpoint_lfs_audit_20261205.json).
- Made the V6 runner portable with repository-relative defaults and CLI path
  overrides. Each data file and weight is checked against its locked SHA-256;
  matching LFS pointer text is reported as unavailable model content and is
  rejected before inference. The V6 protocol retains its exact checkpoint
  hashes, dataset hashes, decoding parameters, and `posthoc_exposed_test`
  label.
- Added Python 3.12 CI with pinned project requirements, offline model-hub
  environment, compile and regression steps. Updated the README, experiment
  index, runbooks, integration history, final report sections, and model
  provenance table.

## Verified formal V4 records

| Check | Result |
|---|---:|
| ID / OOD rows | 162 / 162 |
| Unique sample IDs and base IDs per split | 162 / 162 |
| ID/OOD base-sample and environment pairing | exact match, 162 pairs |
| Run exceptions | 0 / 0 |
| ID/OOD result input SHA-256 | matches Part 1 manifest |
| Train / Dev / Held-out environment counts | 572 / 82 / 163 |
| Environment leakage into ID/OOD | none |
| Supplemental diagnostic rows in formal input | none |
| OOD shuffled feedback content changes | 0 / 162 |
| ID shuffled feedback content changes | 125 / 162 |

Per-condition parse failures remain in the denominator: ID has 22
Executor-feedback Repair, 8 no-feedback Repair, 15 Self-feedback Repair, 3
Self-feedback Verifier, and 25 shuffled Repair failures. OOD has 68, 21, 28,
7, and 68 respectively. Counts are condition-specific and can overlap by
sample.

V4 Direct Candidate success is 0/162 on both ID and OOD because these rows
begin from corrupted candidates and do not call the Generator. The distinct
Direct Generation result is the later V6 generation run, archived separately
as `posthoc_exposed_test` (123/162). V6 ID/OOD scores also retain that
post-hoc status and are not substituted for V4.

The paired analysis uses per-sample outcomes. For no-feedback vs
executor-feedback, rates are 60.5% vs 54.9% on ID (exact p=0.2529) and 51.9%
vs 34.6% on OOD (p=0.000307). For no-feedback vs self-feedback, rates are
60.5% vs 29.6% on ID (p=3.91×10⁻¹⁰) and 51.9% vs 16.7% on OOD
(p=3.23×10⁻¹²). Executor vs shuffled is 54.9% vs 54.3% on ID (p=1.0); on
OOD outcomes are identical and the test is not informative because feedback
content changed on 0/162 rows. P-values are exact, two-sided, and unadjusted.

## Validation performed

- Python 3.12 full suite in the existing local environment: **170 passed**.
- Fresh local Git clone with no external PPNL data: **169 passed, 1 skipped**.
  The skip is `tests/test_load_ppnl.py:34`, which requires the untracked official
  `single_goal` source directory via `PPNL_DATA_DIR`; the raw source is
  intentionally not included in the repository. Fixture-based loader tests
  remain in the passing suite.
- `python3.12 -m compileall -q src scripts tests`: passed.
- `git diff --check`: passed.
- `scripts/audit_final_pipeline_results.py`: passed; checked every candidate,
  branch output, source hash, pair, and Executor result.
- `scripts/analyze_final_pipeline_pairs.py`: passed; a second output matched
  the saved report byte-for-byte.
- `scripts/audit_checkpoint_lfs.py`: passed as an audit; it found matching
  pointer OIDs but **0 materialized/runtime-ready weight files**.
- Frozen shared Train/Dev SHA-256: unchanged and matches the frozen manifest.
- V6 archived reports: ID/OOD rows, `posthoc_exposed_test` status, and counts
  were checked read-only; no V6 inference was rerun.

## Outstanding items

1. Git LFS is not installed and the local LFS object cache is absent. Generator
   v9, Verifier v7 encoder/head, and Repair v6 pointer OIDs match their locked
   hashes, but the actual weight objects are unavailable. The Flan-T5 base and
   independent no-feedback Repair checkpoints are also external/missing. A
   live V6 model replay cannot be performed from this checkout.
2. Member B should confirm the V4 Verification run's GPU model and framework
   versions, and the V4 result-run checkpoint identity.
3. Member C should provide complete V4 feedback Repair training settings and
   hardware/software provenance, V6 Repair training hardware/framework
   details, and locations/provenance for the V4/V6 no-feedback checkpoint
   objects. Missing fields are marked unverified in
   [`MODEL_PROVENANCE.md`](MODEL_PROVENANCE.md).
4. McNemar p-values are not adjusted for the multiple comparisons. OOD shuffled
   feedback is not a content contrast, and V4 Direct Candidate is not a
   Generator evaluation.

## Reproduction commands

```bash
UV_CACHE_DIR=/tmp/uv-cache-p6 uv run --python 3.12 \
  --with-requirements requirements-project6.txt python -m pytest -q
python scripts/audit_final_pipeline_results.py
python scripts/analyze_final_pipeline_pairs.py
python scripts/audit_checkpoint_lfs.py
python scripts/run_v6_locked_evaluation.py --help
```

The first three commands are safe local checks. Running an actual V6 stage
requires materialized, hash-matching weights and is a post-hoc rerun of
previously exposed Test data.
