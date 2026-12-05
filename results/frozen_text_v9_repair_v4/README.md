# Frozen ID/OOD rerun with Verifier v9 and Repair v4

This run replaces the learned Verifier with Text Verifier v9 and keeps the feedback Repair v4 checkpoint and decoding settings fixed. It uses the same 162 ID single-error and 162 OOD double-error candidates as the earlier locked runs. Candidate hashes and Executor outcomes match those runs for all 324 rows. The Generator was not called. Both splits completed without runtime errors.

| Condition | ID repair success | OOD repair success |
| --- | ---: | ---: |
| Self feedback with Verifier v9, this run | 83/162 (51.2%) | 54/162 (33.3%) |
| Self feedback with Trace v1, archived | 48/162 (29.6%) | 27/162 (16.7%) |
| Executor feedback, archived | 89/162 (54.9%) | 56/162 (34.6%) |
| Independent no-feedback Repair, archived | 98/162 (60.5%) | 84/162 (51.9%) |

The v9 rerun correctly identified both the first error step and the reason on 147/162 ID and 149/162 OOD candidates, up from 69/162 and 61/162. It mistakenly accepted 4 ID and 1 OOD candidates, down from 71 and 75. The gain over Trace v1 brings self feedback close to the archived Executor feedback condition. Independent no-feedback Repair still has the highest repair success in both splits.

This is a fixed-checkpoint rerun of previously evaluated frozen splits. All OOD candidates have `goal_not_reached` as the first Executor error. The v9 results were measured on CPU using PyTorch 2.6.0 and Transformers 4.57.6; the baseline results are from earlier HPC runs.

- ID: [report](id/report.json), [per-candidate records](id/records.jsonl)
- OOD: [report](ood/report.json), [per-candidate records](ood/records.jsonl)
- Prior runs: [ID](../final_pipeline_v4_id/README.md), [OOD](../final_pipeline_v4_ood/README.md)
- [Locked configuration used for the rerun](locked_config.yaml) and [Verifier v9 checkpoint provenance](../../docs/VERIFIER_TEXT_V9_RUNBOOK.md)

The report and record copies replace local checkpoint paths with environment variable names. Model fingerprints, raw outputs, prompts, and scores are preserved. The runner was based on commit `e6e408c` with a local change to validate the v9 weights and frozen inputs in Test mode.
