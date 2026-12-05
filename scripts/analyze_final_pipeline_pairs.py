"""Compute paired success comparisons from audited per-sample V4 records."""

from __future__ import annotations

import argparse
import json
from math import comb
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.audit_final_pipeline_results import audit

COMPARISONS = (
    ("no_feedback", "executor_feedback"),
    ("no_feedback", "self_feedback"),
    ("executor_feedback", "shuffled_executor_feedback"),
)


def compare(rows: list[dict], a: str, b: str) -> dict:
    """Return a two-sided exact McNemar comparison for paired binary outcomes."""
    if not rows:
        raise ValueError("paired comparison requires at least one row")
    outcomes = []
    for row in rows:
        try:
            a_success = row["branches"][a]["final_result"]["success"]
            b_success = row["branches"][b]["final_result"]["success"]
        except (KeyError, TypeError) as exc:
            raise ValueError("each record must contain both condition outcomes") from exc
        if type(a_success) is not bool or type(b_success) is not bool:
            raise ValueError("paired condition outcomes must be booleans")
        outcomes.append((a_success, b_success))

    both_success = outcomes.count((True, True))
    both_fail = outcomes.count((False, False))
    a_only = outcomes.count((True, False))
    b_only = outcomes.count((False, True))
    discordant = a_only + b_only
    p_value = (
        min(
            1.0,
            2
            * sum(comb(discordant, k) for k in range(min(a_only, b_only) + 1))
            / 2**discordant,
        )
        if discordant
        else None
    )
    count = len(outcomes)
    rate_a = (both_success + a_only) / count
    rate_b = (both_success + b_only) / count
    return {
        "n_pairs": count,
        "both_success": both_success,
        "both_fail": both_fail,
        "a_success_b_failure": a_only,
        "b_success_a_failure": b_only,
        "a_success_rate": rate_a,
        "b_success_rate": rate_b,
        "b_minus_a_success_rate": rate_b - rate_a,
        "mcnemar_exact_two_sided_p_unadjusted": p_value,
        "discordant_pairs": discordant,
        "mcnemar_applicable": discordant > 0,
    }


def build_report() -> dict:
    records_by_split, audit_summary = audit()
    split_results = {}
    for split, rows in records_by_split.items():
        split_results[split] = {
            "n_pairs": len(rows),
            "comparisons": {
                f"{a} vs {b}": compare(rows, a, b) for a, b in COMPARISONS
            },
            "shuffled_feedback_content_changed": audit_summary[split]["shuffle_changed"],
            "shuffled_feedback_content_unchanged": (
                len(rows) - audit_summary[split]["shuffle_changed"]
            ),
        }
    return {
        "source": "results/final_pipeline_v4_{id,ood}/records.jsonl",
        "method": "paired exact two-sided McNemar test on per-sample success booleans",
        "formal_conditions": ["ID single-error", "OOD double-error"],
        "direct_condition_scope": (
            "V4 Direct is a frozen Dataset Candidate baseline, not Direct Generation."
        ),
        "interpretation_limits": [
            "Each condition pair is matched within base_sample_id; McNemar assumes independent pairs.",
            "P-values are unadjusted across the three comparisons per split.",
            "Zero discordant outcomes make the exact test uninformative; p is null.",
            "OOD shuffled Executor feedback changed content on 0/162 rows, so it is not a feedback-content contrast.",
        ],
        "audit": audit_summary,
        "splits": split_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional path for a derived JSON report.")
    args = parser.parse_args(argv)
    report = build_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
