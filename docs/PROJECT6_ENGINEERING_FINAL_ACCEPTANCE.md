# Project 6 Engineering Final Acceptance

Audit date: 2026-12-06. Baseline: latest fetched `main` at `a2aa86a128f797e2126da8c6d09fc4c319785082`. Recommended configuration: Generator v9 + Text Verifier v9 + Repair v6 Resume Trace + Canonical Executor, pinned by `configs/pipeline_v6_posthoc_locked.json`. This is the repository's recommended post-hoc system identity; V6 ID/OOD remains exposed-test evidence.

## Acceptance ledger

| Area | Status | Evidence / limitation |
|---|---|---|
| A closeout integration | PASS | `d532b41` cherry-picked onto latest main without conflicts; prior analysis, audit, tests and reports retained. |
| Freeze identity and sources | PASS | Seed 42; PPNL commit `5fd0376fc50ae9860bc986085165ebac5675fd44`; seven source hashes/counts and 511 exclusions match frozen manifests. |
| Train / Dev / Held-out | PASS | 17,510 / 2,517 / 4,989 rows and 572 / 82 / 163 environments; all 26 derived hashes checked; source copy found in authorized `AIAA4051_project` checkout and read without copying. Environment sets are disjoint. |
| ID/OOD | PASS | 162 each, one-to-one base IDs and identical environment sets; candidate hashes and Executor labels checked; both disjoint from Train/Dev. |
| Canonical Executor | PASS | Four movement error classes, 0-based step convention, `goal_not_reached` valid/success distinction and C compatibility test checked. |
| V4 formal records | PASS | Existing read-only audit replays candidate plus five conditions for ID/OOD; no run-error rows; Direct is Dataset Candidate, not Direct Generation. Historical formal status retained. |
| V6 archive/config | PASS WITH LIMITS | Three archives row-audited: IDs, plan SHA, candidate Executor labels, every branch terminal Executor result, report counts/rates, locked input SHA, condition set and `posthoc_exposed_test` scope. Mean optimality, feasibility and verifier diagnostic metrics are recorded but not independently recomputed from the original flattened metric rows. No model replay. Independent no-feedback remains its distinct v4 checkpoint. |
| V9 vs Trace paired analysis | PASS | 162 pairs per split; repaired output paired stats and McNemar archived separately; fixed Repair v4 estimand, post-hoc limitation explicit. |
| Model assets | BLOCKED | Git LFS CLI/object store unavailable; 0/7 inspected assets runtime-ready in this checkout. Pointers are not weights. No model inference replay performed. |
| Generator/TextVerifier/Repair live E2E | BLOCKED | Real weights unavailable; only static interface checks and the repository's existing Mock/smoke tests can run. |
| CI / PR | BLOCKED | Branch push succeeded, but GitHub Actions reported no push runs and the GitHub integration rejected PR creation with HTTP 403 (`Resource not accessible by integration`). Local `gh` auth is invalid. Create the PR from the branch URL below; then record CI. |

## Version and experiment boundaries

- V4 stays the historical formal record. V5 stays Development diagnostics.
- V6 is the recommended current system identity, but all ID/OOD metrics remain `posthoc_exposed_test`; no new blind-test claim is made.
- Preserve Direct, Self-feedback, Executor-feedback, and Independent no-feedback as separate conditions. V6 no-feedback continues to use the independent no-feedback v4 checkpoint.
- Do not combine V4 and V6 counts. Do not treat V4 Dataset Candidate Direct as Generator Direct Generation.
- The V9 vs Trace comparison holds the Repair v4 checkpoint and candidate inputs fixed. It is not a whole-system causal estimate.

The archived V6 success counts were rechecked against every row and the report:

| Population | Direct | Self-feedback | Executor-feedback | Independent no-feedback v4 |
|---|---:|---:|---:|---:|
| ID corrupted candidates | 0/162 | 139/162 | 148/162 | 98/162 |
| OOD corrupted candidates | 0/162 | 146/162 | 152/162 | 84/162 |
| Actual Generator outputs | 123/162 | 147/162 | 153/162 | 123/162 |

The ID/OOD Direct values are **Direct Candidate** (the corrupted input path); the Generation population's Direct value is true Generator output. These three post-hoc groups are not pooled.

## Remaining external items

- Obtain/materialize exact pinned LFS/model assets with authorized access, then run a Dev-only E2E smoke test. Do not use exposed ID/OOD to choose settings.
- B: identify the exact Trace v1 checkpoint used and training GPU/software versions if available; record the formal approval/history for the baseline-to-Flan pipeline transition.
- C: supply missing Repair v4 hyperparameters/hardware and V6 training GPU/software versions; confirm no-feedback checkpoint provenance. Existing information is indexed in `docs/MODEL_PROVENANCE.md` and should not be requested again.

V6 archive audit: `scripts/audit_v6_archived_records.py` writes `results/v6_archived_records_audit_20261206.json`. Reproduction commands and other detailed audit outputs are in `docs/MEMBER_A_FINAL_HANDOVER.md`, `results/member_a_engineering_closeout_audit_20261205.json`, and `results/frozen_text_v9_repair_v4_paired_analysis.json`.

Branch compare / PR creation: `https://github.com/qingyangli310/AIAA4051_project/compare/main...codex/final-engineering-freeze?expand=1`.
