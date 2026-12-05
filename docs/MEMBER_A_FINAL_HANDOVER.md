# Member A Engineering Closeout

**Audit date:** 2026-12-05
**Working branch:** `codex/a-engineering-closeout-20261205`
**Scope:** data integrity, frozen data and Executor protocol, paired analysis of the Text Verifier v9 rerun, and reproducibility records. This handover does not alter frozen data, formal result records, checkpoints, or B/C model code.

## 1. Member A scope

Member A owns the PPNL loader and source traceability, canonical environment and sample IDs, environment-level splits, data construction and manifests, the path Executor, and reproducibility/audit tooling. Generation, learned Verification, Repair, and model training are owned by B/C. This closeout reads their recorded artifacts and does not change their implementations.

## 2. Frozen dataset and integrity audit

The freeze is `project6-6x6-seed42-20261116`, seed `42`, from PPNL commit `5fd0376fc50ae9860bc986085165ebac5675fd44`. The frozen manifest records seven official source files: 37,080 raw records, 36,569 converted records, and 511 unreachable records excluded with source provenance. All seven files were present at the pinned local source checkout on audit; their record counts, required fields, SHA-256 values, conversion totals, and excluded source positions matched the frozen Manifest. No raw PPNL source file is Git-tracked.

| Split | Environment count | Record count | Data SHA-256 | Audit result |
|---|---:|---:|---|---|
| Train | 572 | 17,510 | `765e66a975faffedc28893f23eb50dd5b7d1c68e4ee5f27ec08dcb3d842cdd4c` | all rows, canonical IDs, source IDs, BFS shortest paths and Executor labels checked |
| Dev | 82 | 2,517 | `7c3f490b65e21b005fdde4b2d70c1d74dd1db655b065d505c5ce1be28db2f20f` | same row-level checks as Train |
| Held-out | 163 | 4,989 in Manifest | `2f5c39dbd97ef4a1f6b043ad7ccb8e6c884bf80c374b99bf5e6dc001a02cdc89` | Manifest and split isolation checked; full protected JSONL is absent from this checkout, so its rows and payload hash are **UNVERIFIED** here |

Train/Dev/Held-out environment sets are disjoint according to the split manifests. The formal ID/OOD result inputs have 162 rows each, the same 162 `base_sample_id` and `environment_id` pairs, and their environments are contained in the Held-out manifest and disjoint from Train/Dev. The 511-entry `excluded_manifest.json` was checked against the pinned PPNL conversion issue positions; every excluded entry has a unique `source_file`/`source_index` pair.

The audit recomputed all 25 present derived artifact hashes in the frozen Manifest. The one absent artifact is the protected full Held-out payload described above. The locked v4 budget is 4,000 Train examples total (2,000 Generation + 1,000 Verification + 1,000 Repair) and 200 Dev total (100 + 50 + 50).

Machine-readable report: [`member_a_engineering_closeout_audit_20261205.json`](../results/member_a_engineering_closeout_audit_20261205.json). Its status is `PASS_WITH_UNVERIFIED_ITEMS`, because the full Held-out payload was not available for this audit.

## 3. Executor and data protocol audit

The real `src/executor/executor.py` was exercised for normal completion, obstacle collision, out-of-bounds movement, invalid action token, and a path that ends before the goal. Coordinates are `[row, col]`; the first failing action is 0-based. Under the frozen contract, `goal_not_reached` is `valid=true`, `success=false`, with `first_error_step=len(plan)`. The C adapter returns the same result as canonical `execute_plan` for the checked valid path.

This preserves the contract's distinction: `valid` means the executed prefix did not violate a movement rule, while `success` means the goal was reached. A path may therefore be valid but unsuccessful. The existing [`test_executor_compatibility.py`](../tests/test_executor_compatibility.py) pins the separate C Verification-facing mapping (`valid=false` for `goal_not_reached`) and the canonical Executor output side by side; that adapter-level label does not redefine the Executor result. No C-owned module was changed.

The existing formal results audit re-executed the candidate and all five conditions across 324 records, checking each stored final result against the real Executor. It also checked the candidate inputs and their SHA-256 values, all five condition records, pair-manifest membership, ID/OOD matching, and Test/Train/Dev environment isolation. There were 0 run-error rows in either formal split.

## 4. Text Verifier v9 paired analysis

The new read-only analysis pairs V9 with the archived Verification Trace v1 by `base_sample_id`. For every one of the 324 split records, `sample_id`, grid, candidate plan, and recomputed `candidate_plan_sha256` matched. The V9 and Trace reports have matching candidate input hashes: ID `283bde1bc2cdb1005f32a1929607e1f7051ff56fc61e9d0dabeab0d26e6734c8`; OOD `3c44fc60da1c8fae58294e958d5dcb1abde81a307196d9dae537720ab38d068d`.

| Split | V9 self-feedback Repair v4 | Trace v1 self-feedback Repair v4 | Both success | Both fail | V9 only | Trace only | Exact McNemar, two-sided |
|---|---:|---:|---:|---:|---:|---:|---:|
| ID, n=162 | 83/162 (51.23%) | 48/162 (29.63%) | 42 | 73 | 41 | 6 | `1.7717e-7` |
| OOD, n=162 | 54/162 (33.33%) | 27/162 (16.67%) | 22 | 103 | 32 | 5 | `7.4275e-6` |

P-values are exact, unadjusted two-sided McNemar tests over discordant paired success outcomes. The test is appropriate for the matched binary outcomes under the assumption that pairs are independent; ID and OOD are analyzed separately, with no multiplicity adjustment. They describe this already-exposed, post-hoc rerun; they are not fresh blind-test evidence. The paired estimand changes the self-feedback Verifier while holding the Repair v4 checkpoint, candidate, and evaluation split fixed. It is not an end-to-end or whole-system causal estimate.

Verifier outputs changed in raw text for 162/162 records in each split. The semantic tuple (parse status, valid label, first-error step, reason) changed for 97/162 ID and 105/162 OOD. The `valid` label changed for 76 ID and 83 OOD; the first-error step changed for 96 and 105; the reason changed for 95 and 102. Verifier parse failures: V9 0/162 in both splits; Trace v1 3/162 ID and 7/162 OOD. V9 Repair parsing failed for 23 of 158 repair attempts in ID and 68 of 161 in OOD; four ID and one OOD rows did not call Repair because the verifier accepted the candidate. These are not repair parser failures.

Archived context conditions from the V4 records are reported separately: Executor-feedback Repair v4 scored 89/162 ID and 56/162 OOD; the independently trained no-feedback Repair v4 scored 98/162 and 84/162. Neither is included in the V9-vs-Trace McNemar comparison. In particular, the independent no-feedback checkpoint is not the feedback checkpoint with its feedback string hidden.

Machine-readable analysis: [`frozen_text_v9_repair_v4_paired_analysis.json`](../results/frozen_text_v9_repair_v4_paired_analysis.json). The V9 run is recorded as CPU inference with PyTorch 2.6.0 and Transformers 4.57.6; these inference details do not establish training hardware for V9 components or describe earlier HPC training.

## 5. Model and protocol history

The initial Part 1 baseline pinned T5-small (`df1b051c…`) and BART-base (`aadd2ab0…`) in `configs/base.yaml`; the historical CUDA run used seed 42, three epochs, greedy decoding, and an RTX A6000. Its reported Generation Test outcomes were T5-small 0/162 and BART-base 2/162, with selection based on Dev. These models are not Flan-T5, and checkpoint file SHA-256 values are not available in the repository.

The later locked `project6-final-pipeline-v4` configuration uses Flan-T5-base revision `7bcac572…`, 2,000/1,000/1,000 Train examples for Generation/Verification/Repair, 100/50/50 Dev examples, and seed 42. Its task-specific model/checkpoint/data provenance is tabulated in [`MODEL_PROVENANCE.md`](MODEL_PROVENANCE.md). That later pipeline and the original two-model baseline have different scopes and allocations; they must not be described as a controlled model-family comparison. The repository records the locked config and experiment results, but a separate written approval artifact for the transition is **UNVERIFIED**.

The current model lineage is Generator v9; Verification Trace v1; Text Verifier v9; Executor-feedback Repair v4; independently trained no-feedback Repair v4; and later Resume Trace Repair v6. The V9 paired rerun uses Text Verifier v9 and Repair v4, while the earlier V4 records use Trace v1 and Repair v4. Executor-feedback and independent no-feedback Repair are distinct checkpoints. V6 is a later post-hoc run and is not pooled with formal V4.

## 6. Unresolved issues and owner requests

- **Held-out data payload:** provide access to the protected full `data/processed/nov14/heldout_test.jsonl` in an authorized read-only location if a row-level audit is required. This closeout did not copy or expose it.
- **Member B:** confirm the exact Verification Trace v1 checkpoint object used by the archived Test records and, if recorded, the training GPU model and PyTorch/Transformers versions. Confirm the written approval/history for the original T5-small/BART-base to later Flan-T5-base pipeline transition.
- **Member C:** provide missing Executor-feedback Repair v4 hyperparameters and training software/hardware; identify the training GPU and software versions for Resume Trace Repair v6; confirm provenance and location of the independent no-feedback checkpoint objects.
- **Checkpoint object access:** Git LFS pointer checks exist, but the matching model weight objects are not available in this checkout; weight-content SHA verification and local model replay remain **UNVERIFIED**.
- **Legacy audit entry points:** `scripts/audit_shared_training_data.py --skip-remote` was run and stopped at its explicit full Held-out payload/hash requirement; the protected payload is absent. `scripts/audit_frozen_data.py` was not invoked because its CLI rewrites the frozen Manifest and freeze audit output. This closeout instead ran the new read-only audit against available Train/Dev, all PPNL source files, manifests, and formal results.
- The frozen Text Verifier v9 results are post-hoc on previously evaluated ID/OOD sets, and the OOD V4 shuffled-feedback condition changed 0/162 feedback contents. That condition is not a valid feedback-content causal control.

Owner-specific requests and current checkpoint availability are also recorded in [`MODEL_PROVENANCE.md`](MODEL_PROVENANCE.md).

## 7. Reproduction and audit commands

From the repository root, with Python 3.12 and the project's pinned requirements:

```bash
UV_CACHE_DIR=/tmp/uv-cache-engineering-finalization uv run --offline --python 3.12 --with-requirements requirements-project6.txt python scripts/analyze_frozen_text_v9_repair_v4_pairs.py
UV_CACHE_DIR=/tmp/uv-cache-engineering-finalization uv run --offline --python 3.12 --with-requirements requirements-project6.txt python scripts/audit_member_a_closeout.py
UV_CACHE_DIR=/tmp/uv-cache-engineering-finalization uv run --offline --python 3.12 --with-requirements requirements-project6.txt python -m pytest -q
```

The paired analysis reads existing V9 and Trace records and writes only its new analysis JSON. The closeout audit is read-only over frozen files and formal records and writes only its new audit JSON. Neither command trains a model or reconstructs data.

## 8. Validation record

On Python 3.12, the complete repository test suite passed: **174 passed**. The new paired-analysis, Executor compatibility, and closeout-audit tests are included in this run. `scripts/analyze_frozen_text_v9_repair_v4_pairs.py`, `scripts/audit_member_a_closeout.py`, `scripts/audit_final_pipeline_results.py`, `scripts/audit_ppnl.py` (writing only to `/tmp`), and `scripts/audit_checkpoint_lfs.py` (writing only to `/tmp`) completed successfully. The closeout audit status remains `PASS_WITH_UNVERIFIED_ITEMS` solely because the protected full Held-out payload is absent from this checkout.

`python -m compileall -q src scripts tests` passed. The JSON/YAML parser checked 226 repository files (120 JSON, 101 JSONL, 4 YAML, 1 YML); 47 local links in the three changed Markdown files resolved, with 0 missing. The legacy shared-data audit did not pass: it stopped with `Held-out local artifact missing or differs from freeze hash`, the same known unavailable payload. The frozen-data audit CLI was deliberately not run because it writes/replaces frozen audit outputs. `git diff --check` is run again over the exact staged change set before commit.
