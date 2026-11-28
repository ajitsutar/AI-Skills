"""Opt-in offline run policy for one parent; JSON or optional YAML config, JSON results.

validate checks run settings, not the browser/notification/memory configuration.
plan returns eligible configured seeds (not vetted hosts or completed coverage).
The parent still applies plan_sources.py with all existing restrictions and pauses.
Before filter/rank, the parent vets, directly verifies, deduplicates, and annotates
each candidate. verified=true attests to source eligibility and all non-price
requirements for the selected offer. Assign its configured item_id when it matches
a target, including in hottest mode. Never relabel a missed target as discovery.

Candidate: {"verified":true,"offer":{...existing deal_memory candidate...},
"brand":"...","product":"...","category":"...","signals":{"discount":80}}.
For broad offers use deal_kind=frontpage, title, store, final_url, currency,
and price in offer. Do not synthesize item_id or seller. For targets use the
existing item_id and targeted offer fields. Classification fields accept a
label or list of labels (aliases, category memberships, bundle components).
Supply comparable evidence-based signal scores (0..100); omit unknowns. The
parent retains the underlying evidence. Missing exclusion metadata fails closed
when that dimension has rules. Exclusions match contiguous case-folded words.
Rank by descending sum of configured signals, missing scores worth zero, stable
input order on ties. Broad picks require a positive signal. Explicit targets
preserve order and have no cap; in hottest they appear only in targets.
filter is uncapped. Output indices refer to the input array.
Only hand the unchanged selected offer to the existing claim/commit workflow.

expires_at is the first eligible final-run date. Pass --today in the watch timezone
and --state pointing to a dedicated, initially absent file for that watch.
final_due permits the full final scan and forces a report, even when empty.
The parent holds the existing overlap guard from plan through finalization;
reconcile its scan/report checkpoints before resuming a final_due run.
After confirmed final reporting call finalize --report-confirmed. Only the first create returns
finalized_now=true. Keep the receipt; an interrupted/corrupt receipt blocks
retry for manual reconciliation. It is not a delivery or scheduler record.
"""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re

from deal_memory import KeyPolicy, _read_config, identity_payload


SIGNALS = ("discount", "popularity", "time_sensitivity")
DIMENSIONS = ("brand", "product", "category")
FRONTPAGE = KeyPolicy(hottest=True)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (int, float) and 0 <= value < float("inf")


def local_date(value):
    if type(value) is date:  # PyYAML decodes unquoted calendar dates.
        return value
    require(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
            "expected a local YYYY-MM-DD date")
    return date.fromisoformat(value)


def words(value):
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def settings(cfg):
    require(isinstance(cfg, dict), "config must be an object")
    mode = cfg.get("mode", "targeted")
    require(mode in ("targeted", "hottest"), "invalid mode")
    items = cfg.get("items", [])
    require(isinstance(items, list) and (items or mode == "hottest"), "targeted needs items")
    ids = set()
    for item in items:
        require(isinstance(item, dict) and string(item.get("id")) and item["id"] not in ids,
                "expected unique item ids")
        ids.add(item["id"])
        cap = item.get("threshold")
        require(isinstance(cap, dict) and number(cap.get("amount")) and string(cap.get("currency"))
                and cap.get("comparator", "<=") in ("<", "<="), "invalid item threshold")
    sources = cfg.get("sources", [])
    require(isinstance(sources, list), "sources must be a list")
    for s in sources:
        require(isinstance(s, dict) and string(s.get("name"))
                and type(s.get("enabled", True)) is bool, "invalid source")
        for key in ("urls", "search_queries"):
            require(isinstance(s.get(key, []), list) and all(map(string, s.get(key, []))),
                    f"invalid source {key}")
    scope = cfg.get("source_scope", "discover")
    require(scope in ("discover", "only_listed"), "invalid source_scope")
    limit = cfg.get("max_items", 5)
    require(type(limit) is int and limit >= 1, "max_items must be a positive integer")
    signals = cfg.get("hotness", list(SIGNALS))
    require(isinstance(signals, list) and signals and all(k in SIGNALS for k in signals)
            and len(set(signals)) == len(signals), "invalid hotness list")
    empty = cfg.get("empty_run_report", "brief")
    require(empty in ("brief", "silent"), "invalid empty_run_report")
    exclusions = cfg.get("exclusions", {})
    require(isinstance(exclusions, dict) and not exclusions.keys() - set(DIMENSIONS),
            "invalid exclusion dimensions")
    for rules in exclusions.values():
        require(isinstance(rules, list) and all(string(r) and words(r) for r in rules),
                "exclusions require lists of terms")
    amendments = cfg.get("amendments", [])
    require(isinstance(amendments, list), "amendments must be a list")
    normalized = []
    for entry in amendments:
        require(isinstance(entry, dict) and string(entry.get("change")), "invalid amendment")
        normalized.append({**entry, "date": local_date(entry.get("date")).isoformat()})
    expiry = None
    if "expires_at" in cfg:
        expiry = local_date(cfg["expires_at"]).isoformat()
        require(string(cfg.get("watch_name")), "expiry requires stable watch_name")
    return {"mode": mode, "items": items, "source_scope": scope,
            "sources": [s for s in sources if s.get("enabled", True)],
            "disabled_sources": [s for s in sources if not s.get("enabled", True)],
            "max_items": limit if mode == "hottest" else None,
            "hotness": signals if mode == "hottest" else [], "exclusions": exclusions,
            "empty_run_report": empty, "amendments": normalized, "expires_at": expiry}


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def lifecycle(cfg, today, state, finalize):
    expiry = cfg.get("expires_at")
    if expiry is None:
        require(not finalize and state is None, "finalize/state requires expires_at")
        return {"status": "active"}
    expiry = local_date(expiry).isoformat()
    day = local_date(today)
    require(state is not None, "expiring watches require --state")
    identity = {"status": "finalized", "watch_name": cfg["watch_name"], "expires_at": expiry}
    try:
        receipt = read(state)
    except FileNotFoundError:
        if day < local_date(expiry):
            require(not finalize, "cannot finalize before expires_at")
            return {"status": "active"}
        if not finalize:
            return {"status": "final_due"}
        receipt = {**identity, "finalized_on": today}
        try:
            with state.open("x", encoding="utf-8") as stream:
                json.dump(receipt, stream)
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            receipt = read(state)
        else:
            return {**receipt, "finalized_now": True}
    require(isinstance(receipt, dict) and all(receipt.get(k) == v for k, v in identity.items())
            and local_date(receipt.get("finalized_on")) >= local_date(expiry),
            "invalid lifecycle receipt or different watch/expiry; reconcile before proceeding")
    return {**identity, "finalized_on": receipt["finalized_on"], "finalized_now": False}


def evaluate(row, policy, targets):
    if not isinstance(row, dict) or row.get("verified") is not True:
        return "not_verified", 0
    offer = row.get("offer")
    if (not isinstance(offer, dict) or not number(offer.get("price"))
            or not all(string(offer.get(k)) for k in ("currency", "store"))):
        return "incomplete_offer", 0
    kind = offer.get("deal_kind", "targeted")
    if kind == "frontpage":
        if policy["mode"] != "hottest" or "item_id" in offer:
            return "wrong_deal_kind", 0
        try:
            identity_payload(offer, FRONTPAGE)  # Fixed frontpage contract; no ledger access.
        except ValueError:
            return "incomplete_offer", 0
    elif kind != "targeted":
        return "wrong_deal_kind", 0
    elif not string(offer.get("item_id")) or offer["item_id"] not in targets:
        return "unknown_target", 0
    elif not all(string(offer.get(k)) for k in ("product_url", "seller")):
        return "incomplete_offer", 0
    for key, rules in policy["exclusions"].items():
        if not rules:
            continue
        value = row.get(key)
        labels = value if isinstance(value, list) else [value]
        if not labels or not all(string(v) and words(v) for v in labels):
            return "unknown_" + key, 0
        if any(f" {words(r)} " in f" {words(v)} " for v in labels for r in rules):
            return "excluded_" + key, 0
    if kind == "targeted":
        cap = targets[offer["item_id"]]["threshold"]
        if offer["currency"].casefold() != cap["currency"].casefold():
            return "currency_mismatch", 0
        price, limit = offer["price"], cap["amount"]
        if price > limit or (price == limit and cap.get("comparator") == "<"):
            return "threshold_miss", 0
        return None, 0
    scores = row.get("signals", {})
    if (not isinstance(scores, dict) or any(k not in SIGNALS or not number(v) or v > 100
                                            for k, v in scores.items())):
        return "invalid_signals", 0
    used = [scores[k] for k in policy["hotness"] if k in scores]
    return (None, sum(used)) if any(used) else ("missing_positive_hotness", 0)


def select(policy, candidates, rank):
    require(isinstance(candidates, list), "candidates must be a JSON array")
    targets = {item["id"]: item for item in policy["items"]}
    accepted, matched, rejected = [], [], []
    for i, row in enumerate(candidates):
        reason, score = evaluate(row, policy, targets)
        if reason:
            rejected.append({"index": i, "reason": reason})
        else:
            offer = row["offer"]
            separate = policy["mode"] == "hottest" and offer.get("deal_kind") != "frontpage"
            (matched if separate else accepted).append({"index": i, "offer": offer, "score": score})
    omitted = []
    if rank and policy["mode"] == "hottest":
        accepted.sort(key=lambda r: -r["score"])
        cap = policy["max_items"]
        omitted = [r["index"] for r in accepted[cap:]]
        accepted = accepted[:cap]
    return {"selected": accepted, "targets": matched, "rejected": rejected, "over_cap": omitted,
            "empty_run_report": policy["empty_run_report"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "plan", "filter", "rank", "finalize"):
        sub = commands.add_parser(name)
        sub.add_argument("--config", type=Path, required=True)
        if name != "validate":
            sub.add_argument("--today", help="YYYY-MM-DD in the watch timezone (required with expiry)")
            sub.add_argument("--state", type=Path, help="dedicated finalization receipt (required with expiry)")
        if name in ("filter", "rank"):
            sub.add_argument("--candidates", type=Path, required=True)
        if name == "finalize":
            sub.add_argument("--report-confirmed", action="store_true", required=True,
                             help="attest that the final report was confirmed")
    args = parser.parse_args()
    try:
        cfg = _read_config(str(args.config))
        policy = settings(cfg)
        if args.command == "validate":
            result = {"valid": True, "mode": policy["mode"]}
        else:
            result = lifecycle(cfg, args.today, args.state, args.command == "finalize")
            if result["status"] in ("active", "final_due"):
                if result["status"] == "final_due":
                    policy["empty_run_report"] = "brief"
                if args.command == "plan":
                    result.update(policy, coverage="not_evaluated")
                elif args.command in ("rank", "filter"):
                    result.update(select(policy, read(args.candidates), args.command == "rank"))
        print(json.dumps(result, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
