"""Create blank, independently usable annotation sheets for the supplied source records."""
import argparse
import json
from pathlib import Path


def build(source):
    records = source.get("documents") if isinstance(source, dict) else source
    if not isinstance(records, list) or not records:
        raise ValueError("Supply a nonempty document array or documents field")
    keys = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each document must be an object")
        key = record.get("id")
        if not isinstance(key, str) or not key.strip() or key in keys:
            raise ValueError("Supply distinct, nonempty source record IDs before blinding")
        keys.append(key)
    fields = ("clause", "quoted_span", "issuer", "metric_period_basis", "negation_target",
              "event_class", "revision_or_duplicate", "published_time", "first_available_time",
              "cutoff_eligible", "uncertainty")

    def sheet():
        return [dict(source_id=key, **dict.fromkeys(fields)) for key in keys]

    return {
        "reviewer_a": sheet(),
        "reviewer_b": sheet(),
        "adjudication": [dict(source_id=key, clause=None, disputed_field=None,
                              final_label=None, source_span=None, rationale=None) for key in keys],
        "scored_units": 0,
        "status": "Blank sheets; independent labels and sealed predictions are required for scoring.",
    }




def testing_plan(source):
    """Return unrated independent worksheets, scoring rules and a separate event-study design."""
    plan = build(source)
    plan["annotation_procedure"] = {
        "unit": "A source version and clause, its issuer and event, the cited span, and the field being labeled.",
        "assignment": "Give each annotator the same versioned sources and one blank sheet. Withhold predictions, returns and the other sheet. Lock each completed sheet before resolving disagreements.",
        "adjudication": "A third reviewer compares both locked labels, explains each disagreement against the original span and freezes the final label before opening predictions.",
        "extraction_metrics": "Report counts of labelable and unknown units by field. Measure reviewer agreement on doubly labeled units, preserve the disagreement table, then compare predictions against frozen labels. Report per-class confusion counts, precision and recall with their denominators. A zero denominator has no rate.",
    }
    plan["event_study"] = {
        "status": "Design only, no outcome measurements",
        "timing": "Preserve publication, first observed or tradable time, revisions and decision cutoffs. Deduplicate syndicated copies and quarantine invalid clock ordering. Predeclare the entry, holding period and exit.",
        "comparison": "Predefine comparable non-event issuers or matched non-event sessions at the same decision times. State the matching variables and benchmark before inspecting outcomes.",
        "confounding": "Flag concurrent earnings, guidance changes and overlapping windows. Group events by issuer and date, account for dependence and report sensitivity with contaminated events excluded.",
        "net_outcomes": "Require point-in-time prices, corporate actions, liquidity, spreads, fees and feasible entry and exit. Report denominators, uncertainty and residual gaps. Keep return results separate from extraction accuracy.",
    }
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(json.loads(args.source.read_text(encoding="utf-8-sig"))), indent=2))
