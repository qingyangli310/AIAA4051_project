# Generator v9, TextVerifierV9, Repair v6: live CUDA evaluation

All three evaluation runs completed on 2026-12-01 with 162/162 rows and zero
row-level runtime errors. Every model was inferred live. No archived Verifier
predictions were substituted. Settings were locked before these runs; no
training or decoding changes were selected on the resulting Test scores.

These are **post-hoc evaluations of previously exposed frozen Test data**,
not fresh blind tests. The formal v4 results remain unchanged.

| Input population | Direct | Self-feedback | Executor-feedback | Independent no-feedback v4 |
|---|---:|---:|---:|---:|
| Frozen ID single-error candidates | 0/162 | 139/162 (85.8%) | 148/162 (91.4%) | 98/162 (60.5%) |
| Frozen OOD double-error candidates | 0/162 | 146/162 (90.1%) | 152/162 (93.8%) | 84/162 (51.9%) |
| Generator v9 on held-out grids | 123/162 (75.9%) | 147/162 (90.7%) | 153/162 (94.4%) | 123/162 (75.9%) |

ID/OOD rows contain deliberately corrupted candidates. Their Direct zero
scores are input-candidate scores, not Generator accuracy. The last row is
the actual generate-verify-repair experiment and must be reported separately.
ID and OOD share held-out environments and are paired, not independent sets
of grids.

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
