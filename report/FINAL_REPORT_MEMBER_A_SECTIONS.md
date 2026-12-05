# Final report sections: data and execution

This file supplies evidence-backed text for Sections 3.1, 4, 5 (data quality
and paired analysis), and 9 of the final report. It separates the formal V4
results from Dev diagnostics and the later post-hoc V6 evaluation.

## 3.1 Grid and Executor

Each planning instance is a rectangular grid with a start cell, a goal cell,
and a set of blocked cells. The PPNL source encodes free cells, obstacles,
start, and goal as `0`, `1`, `2`, and `3`, respectively. The loader converts
the grid to explicit dimensions and coordinates in `[row, col]` order. A plan
is an ordered sequence of the four action tokens `up`, `down`, `left`, and
`right`; moving up or down changes the row, while moving left or right changes
the column.

The canonical deterministic Executor applies actions in order and stops at
the first invalid token, out-of-bounds move, or obstacle collision. It returns
the final position, number of executed actions, and a trace containing the
start and every successfully reached cell. `valid` records whether execution
obeyed the movement rules; `success` additionally requires that the final
position is the goal. Thus, a collision, boundary violation, or invalid token
has `valid=false` and `success=false`, while a legal but incomplete route has
`valid=true`, `success=false`, and reason `goal_not_reached`. Action errors use
0-based indices. For `goal_not_reached`, the step is `len(plan)`, the position
immediately after the last action. The four reason labels are
`obstacle_collision`, `out_of_bounds`, `invalid_action_token`, and
`goal_not_reached`.

The environment identifier is a stable SHA-256 over the grid dimensions and
sorted obstacle coordinates. Start, goal, and plan are excluded so different
tasks on the same obstacle layout remain in the same environment split. BFS
uses the fixed neighbor order up, down, left, right to produce a canonical
shortest path; this is used for data validation and trusted optimality scoring
only when a declared shortest/optimal length agrees with BFS.

## 4. Dataset and Experimental Setup

The source is the PPNL `llms-as-path-planners` repository at commit
`5fd0376fc50ae9860bc986085165ebac5675fd44`. The seven audited files contain
37,080 raw records; 36,569 are convertible and 511 unreachable records are
listed in the excluded manifest rather than treated as normal examples. The
standard 6×6 experiment uses the four 6×6 source files only: 25,080 raw rows,
25,016 converted rows, and 64 unreachable exclusions. The other three source
files are provenance-audited but do not enter the standard 6×6 main dataset.
Per-file source counts and hashes are in
[`data_freeze_audit_20261116.json`](../results/data_freeze_audit_20261116.json)
and the frozen dataset manifest.

With seed 42, unique environment IDs were split before samples were assigned:
Train contains 572 environments and 17,510 rows; Dev contains 82 environments
and 2,517 rows; Held-out contains 163 environments and 4,989 rows. The realized
row proportions are 70.01%, 10.04%, and 19.95%. The three environment sets are
disjoint. Within the final V4 training budget, Generation, Verification, and
Repair use 2,000, 1,000, and 1,000 training rows, respectively (4,000 total);
the corresponding Dev allocations are 100, 50, and 50 (200 total), with no
more than three epochs. The exact configuration is
[`final_pipeline_v4_locked.yaml`](../configs/final_pipeline_v4_locked.yaml).

The held-out condition files contain 162 one-to-one paired base samples. ID
uses one injected error per candidate; OOD uses two independently replayable
errors at distinct logical locations. Both conditions use the same
`base_sample_id` and `environment_id` for each pair, and neither condition
overlaps Train or Dev environments. One of the 163 held-out base environments
was not eligible for a paired corruption and remains an exception rather than
being duplicated. The formal result inputs are pinned by SHA-256 in the Part 1
manifest: ID `283bde1bc2cdb1005f32a1929607e1f7051ff56fc61e9d0dabeab0d26e6734c8`
and OOD `3c44fc60da1c8fae58294e958d5dcb1abde81a307196d9dae537720ab38d068d`.

### Data construction and provenance

The loader preserves the source filename and row index and derives stable
`base_sample_id` values from the pinned PPNL commit and source location.
Environment IDs are derived only from dimensions and obstacles. BFS verifies
each canonical shortest path with the Executor; official paths remain
separately identified and are not assumed optimal. The Nov 15 pair manifest
retains each mutation's operation, position, seed, before/after path, and
Executor result. The audit rechecks both single-error inputs and all OOD
independent and sequential replays.

The formal ID mutation counts are action substitution 41, action deletion 41,
action insertion 40, and premature stopping 40. Across OOD's 162 pairs, the
324 mutation operations comprise 102 substitutions, 57 deletions, 134
insertions, and 31 premature stops. OOD's pairwise operation combinations are
recorded in the frozen manifest. In the resulting candidates, the first
Executor reason is `goal_not_reached` for 119/162 ID rows and 162/162 OOD rows;
the remaining ID reasons are 28 obstacle collisions and 15 out-of-bounds
moves. This describes the first observed execution error, not the injected
operation type.

## 5. Results: data quality and paired analysis

The read-only audit re-executes every formal V4 candidate and every final
condition output with the canonical Executor. It found 162 ID records and 162
OOD records, 162 unique sample IDs and base IDs per condition, 0 row-level run
exceptions, matching ID/OOD environment sets, and no Train/Dev environment
overlap. Formal result input hashes match their manifests; frozen ID/OOD source
records and pair manifest cover the same 162 base IDs. Direct is the untouched
input candidate in this Dataset Candidate evaluation. It is **not Direct
Generation**: the Generator is not called in this mode, and the V4 result rows
store `generation=null`.

### Formal V4 success outcomes

| Condition | ID, n=162 | OOD, n=162 |
|---|---:|---:|
| Direct Candidate | 0/162 (0.0%) | 0/162 (0.0%) |
| Self-feedback | 48/162 (29.6%) | 27/162 (16.7%) |
| Executor-feedback | 89/162 (54.9%) | 56/162 (34.6%) |
| Independent no-feedback Repair | 98/162 (60.5%) | 84/162 (51.9%) |
| Shuffled Executor-feedback | 88/162 (54.3%) | 56/162 (34.6%) |

These are end-of-pipeline success counts from the per-example V4 `records.jsonl`
files. They do not turn the Direct Candidate row into a Generator success
measurement. All five conditions are reported with the same denominator of
162 in each split.

### Paired comparisons

For each comparison, A and B below name the first and second method in the
comparison title. The table reports both-success, both-failure, A-success/B-
failure, and B-success/A-failure pairs, followed by the exact two-sided
McNemar p-value. Success-rate differences are B minus A.

| Split and comparison | Both success | Both fail | A only | B only | A rate | B rate | B−A | Exact p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ID: No-feedback vs Executor-feedback | 69 | 44 | 29 | 20 | 60.5% | 54.9% | −5.6 pp | 0.2529 |
| ID: No-feedback vs Self-feedback | 39 | 55 | 59 | 9 | 60.5% | 29.6% | −30.9 pp | 3.91×10⁻¹⁰ |
| ID: Executor-feedback vs Shuffled | 72 | 57 | 17 | 16 | 54.9% | 54.3% | −0.6 pp | 1.0000 |
| OOD: No-feedback vs Executor-feedback | 41 | 63 | 43 | 15 | 51.9% | 34.6% | −17.3 pp | 0.000307 |
| OOD: No-feedback vs Self-feedback | 19 | 70 | 65 | 8 | 51.9% | 16.7% | −35.2 pp | 3.23×10⁻¹² |
| OOD: Executor-feedback vs Shuffled | 56 | 106 | 0 | 0 | 34.6% | 34.6% | 0.0 pp | not informative |

The exact tests use the discordant pairs and assume independent base-sample
pairs. The p-values are unadjusted across the three comparisons within each
split. The OOD shuffled-feedback record confirms 0/162 feedback-content
changes; Executor and shuffled outcomes are identical, so this is not a
feedback-content causal contrast and the McNemar test has no discordant pair.
For ID, feedback content changed on 125/162 rows. This does not remove the
other design and model limitations described below.

The separate V6 run is explicitly marked `posthoc_exposed_test`. Its archived
report records ID candidate success of 139/162 (Self), 148/162 (Executor),
and 98/162 (no-feedback); OOD candidate success is 146/162, 152/162, and
84/162. V6 also ran the Generator on held-out grids: Direct Generation was
123/162, Self-feedback 147/162, Executor-feedback 153/162, and no-feedback
123/162. These later V6 numbers are not replacements for the formal V4 table,
and the V6 ID/OOD Direct Candidate rows are not Generator results. See
[`REPAIR_V6_FULL_TEST.md`](../results/REPAIR_V6_FULL_TEST.md).

### Parsing and execution quality

Both V4 runs completed all 162 rows with no row-level runtime errors. Parse
failures were retained in the denominators and logged per condition. ID had
22 Executor-feedback Repair parse failures, 8 no-feedback Repair failures, 15
Self-feedback Repair failures, 3 Self-feedback Verifier failures, and 25
shuffled Repair failures. OOD had 68, 21, 28, 7, and 68 such failures,
respectively. These counts are condition-specific and may overlap across
conditions; they must not be summed as unique samples.

## 9. Limitations

The main experiment uses one seed and one 6×6 single-goal planning setup; it
does not establish performance across grid sizes or task families. The
environment split prevents map-layout leakage across Train, Dev, and Held-out,
but all final reported held-out results are already exposed in the repository.
V6 is therefore a post-hoc evaluation, not a fresh blind Test. Dev results
from V5 or other exploratory runs are for model selection and diagnosis only.

The formal V4 Dataset Candidate comparison isolates Verification and Repair
on fixed corrupted candidates. Its Direct Candidate condition is an
input-path baseline, not end-to-end Generator evaluation. The separate V6
generation stage measures Generator output, but it is post-hoc and uses a later
model lineup. Results from these protocols cannot be pooled as if they were a
single matched experiment.

The OOD shuffled-feedback content changed on 0/162 examples. Its outcome
comparison cannot support a claim about the effect of feedback content. The
ID shuffled input did change on 125/162 rows, but one shuffle implementation
does not by itself establish a general causal mechanism. McNemar p-values are
unadjusted across comparisons, and conclusions depend on independent paired
base samples.

Some V4 condition outputs have nonzero parsing failures, which remain scored
as failures. The current checkout contains matching Git LFS pointer metadata
for Generator v9, Verifier v7 and Repair v6, but not the actual weight objects;
the Git LFS client and LFS object cache are also unavailable. The V6 runs are
therefore supported here by their archived per-example reports, not by a new
local model replay. Training reports do not record a GPU model for every
checkpoint, and missing hardware details must remain marked as unavailable.
