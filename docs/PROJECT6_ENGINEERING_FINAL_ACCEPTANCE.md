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
| V6 archive/config | PASS | All three summaries recomputed from archived rows, including feasibility, optimality, repair and verifier metrics. BFS references, Executor results and Verifier fingerprints verified. See [final integration audit](FINAL_INTEGRATION_AUDIT.md) for runtime and checkpoint limits. |
| V9 vs Trace paired analysis | PASS | 162 pairs per split; repaired output paired stats and McNemar archived separately; fixed Repair v4 estimand, post-hoc limitation explicit. |
| Model assets | PASS | GitHub runner materialized and hashed all five locked assets. Four local downloads remain partial. [Evidence](WEIGHT_ACCEPTANCE_20261210.md). |
| Generator/TextVerifier/Repair live E2E | PASS | GitHub CPU runner completed 3 Dev rows, 3 learned Verifier calls and 2 real Repair calls. Direct 2/3, Self-feedback 3/3, Executor-feedback 3/3. Nine terminal results replayed independently. |
| Main CI | PASS | The integration baseline passed [GitHub Actions run 48203437878](https://github.com/qingyangli310/AIAA4051_project/actions/runs/48203437878). |

## Version and experiment boundaries

- V4 stays the historical formal record. V5 stays Development diagnostics.
- V6 is the recommended current system identity, but all ID/OOD metrics remain `posthoc_exposed_test`; no new blind-test claim is made.
- The current feedback smoke uses Direct, Self-feedback and Executor-feedback. The original locked V6 archive includes the independent V4 no-feedback checkpoint. The separately archived Independent V6 No-feedback experiment is historical evidence and has no current checkpoint delivery requirement.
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

- Local workstation weights need further transfer for local inference. GitHub runner download and real Dev inference passed.
- B: identify the exact Trace v1 checkpoint used and training GPU/software versions if available; record the formal approval/history for the baseline-to-Flan pipeline transition.
- C: supply missing Repair v4 hyperparameters/hardware and V6 training GPU/software versions; confirm no-feedback checkpoint provenance. Existing information is indexed in `docs/MODEL_PROVENANCE.md` and should not be requested again.

V6 archive audit: `scripts/audit_v6_archived_records.py` writes `results/v6_archived_records_audit_20261206.json`. Reproduction commands and other detailed audit outputs are in `docs/MEMBER_A_FINAL_HANDOVER.md`, `results/member_a_engineering_closeout_audit_20261205.json`, and `results/frozen_text_v9_repair_v4_paired_analysis.json`.

Branch compare / PR creation: `https://github.com/qingyangli310/AIAA4051_project/compare/main...codex/final-engineering-freeze?expand=1`.
