# Generator v9, TextVerifierV9, Repair v6: frozen ID/OOD evaluation

The selected system uses Repair v6 Resume Trace with Executor-feedback. The
final report uses the **independently trained Repair v6 no-feedback checkpoint**
as its no-feedback baseline. That baseline was evaluated separately on the
same frozen ID/OOD candidates. The independent V6 baseline is an archived experiment. Its summary and recorded hashes remain available. Its per-sample output and actual weight bytes were not verified, and the selected feedback pipeline has no dependency on that checkpoint.

All three original pipeline runs completed on 2026-12-01 with 162/162 rows and zero
row-level runtime errors. Every model was inferred live. No archived Verifier
predictions were substituted. Settings were locked before these runs; no
training or decoding changes were selected on the resulting Test scores.

V4 and V6 were evaluated on the same frozen held-out ID and OOD candidate
files, with matching input SHA-256 digests and 162 candidates per split.
Held-out environments are disjoint from Train and Dev. The archived V6
runner records `posthoc_exposed_test` for reuse of the frozen test files
previously evaluated with V4. See the [freeze audit](data_freeze_audit_20261116.json).

| Input population | Direct | Self-feedback (v6 Resume) | Executor-feedback (v6 Resume) | Independent no-feedback v6 |
|---|---:|---:|---:|---:|
| Frozen ID single-error candidates | 0/162 | 139/162 (85.8%) | 148/162 (91.36%) | 122/162 (75.31%) |
| Frozen OOD double-error candidates | 0/162 | 146/162 (90.1%) | 152/162 (93.83%) | 122/162 (75.31%) |

ID/OOD rows contain deliberately corrupted candidates. Their Direct zero
scores measure the unmodified input candidates.
ID and OOD share held-out environments and are paired, not independent sets
of grids.

The independent v6 no-feedback checkpoint was initialized from Generator v9,
trained for three epochs on 500 no-feedback examples, and evaluated with four
beams. It rewrites the complete path without an error diagnosis. It scored
78/100 (78%) on the archived Dev100 Generator candidates. On the frozen
candidates, the v6 Resume Executor-feedback system solved 26 more ID cases
and 30 more OOD cases. The comparison includes both checkpoint and repair
procedure differences. The new checkpoint and input hashes are recorded in
[the independent baseline report](repair_v6_independent_no_feedback_report.json).
See [the independent baseline runbook](../docs/REPAIR_V6_RUNBOOK.md#independent-v6-no-feedback-baseline)
for the training and evaluation commands.
The original per-run archives and [locked reproduction config](../configs/pipeline_v6_posthoc_locked.json)
retain the v4 no-feedback checkpoint used on December 1.

The original live generate-verify-repair run on held-out grids remains a
separate evaluation:

| Input population | Direct | Self-feedback (v6 Resume) | Executor-feedback (v6 Resume) | Archived independent no-feedback v4 |
|---|---:|---:|---:|---:|
| Generator v9 on held-out grids | 123/162 (75.9%) | 147/162 (90.7%) | 153/162 (94.4%) | 123/162 (75.9%) |

| Metric | ID Self | ID Executor | OOD Self | OOD Executor |
|---|---:|---:|---:|---:|
| Feasibility | 88.3% | 91.4% | 90.7% | 93.8% |
| Mean optimality, successful outputs | 0.8164 | 0.8249 | 0.5890 | 0.5814 |
| First-error localization | 90.7% | ground truth | 92.0% | ground truth |

Higher OOD success does not mean uniformly easier OOD planning. Preserving the
candidate prefix and regenerating a suffix can yield long detours; OOD
optimality is markedly lower. The frozen sets also have different failure-type
mixtures. Consult per-reason metrics and mutation provenance before drawing a
generalization conclusion. Verifier binary Macro-F1 on these all-invalid
candidate sets lacks positive-class coverage; use the mixed generator-output
evaluation (Macro-F1 0.9007, first-error accuracy 0.9487) for that comparison.

Rejected resume states and constraint exhaustion stay in the denominator:
ID self has one invalid resume and four exhausted candidate lists; ID executor
has two exhausted lists. OOD self has three exhausted lists. These are scored
Repair failures despite zero row-level exceptions.

Source records and full metrics:

- `pipeline_v6_live_id/{report.json,records.jsonl}`
- `pipeline_v6_live_ood/{report.json,records.jsonl}`
- `pipeline_v6_live_generation/{report.json,records.jsonl}`

Locked hashes and decoding: `configs/pipeline_v6_posthoc_locked.json`.
Pipeline runtime excluding model loading: ID 272.83 s, OOD 314.73 s,
generation 170.74 s. See `docs/REPAIR_V6_RUNBOOK.md` for reproduction.
