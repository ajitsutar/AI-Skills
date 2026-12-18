"""Compare headline filters on one ordered tape. Only one rule can request a paper simulation."""
import argparse
from datetime import timedelta
import json
from pathlib import Path
import re
import unicodedata

from news_calendar import sessions
from news_driven import (_Session, digest, instant, integer, iso, probability, require,
                         shape, signed_score, strict_load, tape_event, token, validate)


def _setup(doc):
    shape(doc, "policy rules paper_rule events")
    p, rules = doc["policy"], doc["rules"]
    start, end = validate(p)
    day = start.date().isoformat()
    grid = sessions(day, day)
    require(grid and instant(grid[0]["open"]) <= start < end <= instant(grid[0]["close"]),
            "outside regular XNYS session")
    require(type(doc["events"]) is list and type(rules) is dict and 2 <= len(rules) <= 32, "invalid comparison")
    for name, rule in rules.items():
        token(name)
        shape(rule, "mode window_s strong_score")
        mode = rule["mode"]
        require(mode in ("control", "first", "corroborated", "selective"), "unknown rule")
        if mode in ("corroborated", "selective"):
            require(integer(rule["window_s"]) <= 86400, "bad confirmation window")
        else:
            require(rule["window_s"] is None, "unexpected window")
        if mode == "selective":
            require(probability(rule["strong_score"]) > probability(p["min_score"]), "bad strong threshold")
        else:
            require(rule["strong_score"] is None, "unexpected strong score")
    name = doc["paper_rule"]
    require(token(name) in rules and rules[name]["mode"] != "control", "choose a screened paper rule")
    return _Session(p)


def _context(c, received, now):
    shape(c, "assessed_at evidence instrument issuer_verified topic origin material conflict analyst rating target")
    require(received <= instant(c["assessed_at"]) <= now, "context unavailable")
    for k in ("topic", "origin", "evidence", "instrument"):
        token(c[k])
    for k in ("issuer_verified", "material", "conflict", "analyst"):
        require(type(c[k]) is bool, "invalid review flag")
    for k in ("rating", "target"):
        require(c[k] in ("up", "flat", "down", "new", "unknown", "none"), "invalid analyst direction")


def _screen(c, text, catalyst):
    if c["conflict"] or "down" in (c["rating"], c["target"]):
        return "ADVERSE_OR_CONFLICTING"
    if not c["material"]:
        return "IMMATERIAL"
    # A tripwire for contradictions in the trusted review, never a source of positive labels.
    hints = text + " " + catalyst.casefold().replace("_", " ")
    if re.search(r"\b(downgrad\w*|cut[s]?|slash\w*|lower(?:s|ed|ing)?|reduc\w*|trim\w*)\b", hints):
        return "RECHECK_DIRECTION"
    if c["analyst"]:
        if c["rating"] == "up" and re.search(r"\b(maintain\w*|reiterat\w*|unchanged)\b", text):
            return "RECHECK_DIRECTION"
        if "unknown" in (c["rating"], c["target"]) or not (c["rating"] == "up" or c["target"] == "up"):
            return "NO_VERIFIED_IMPROVEMENT"
    elif (c["rating"] != "none" or c["target"] != "none" or
          re.search(r"\b(analysts?|upgrad\w*|maintain\w*|reiterat\w*|ratings?|target[s]?|pt)\b", hints)):
        return "RECHECK_ANALYST"
    return None


def _match(rule, current, previous):
    mode = rule["mode"]
    if mode in ("control", "first"):
        return "FIRST", []
    if mode == "selective" and not current["analyst"] and current["tone"] >= probability(rule["strong_score"]):
        return "STRONG", []
    window = timedelta(seconds=rule["window_s"])
    for item in reversed(previous):
        if current["time"] - item["time"] > window:
            break
        if (current["origin"] != item["origin"] and current["evidence"] != item["evidence"] and
                timedelta(0) <= current["receipt"] - item["receipt"] <= window):
            return "CONFIRMED", [item["key"]]
    return "WAITING", []


class _Comparison:
    def __init__(self, doc):
        self.book = _setup(doc)
        self.rules, self.chosen = doc["rules"], doc["paper_rule"]
        self.binding = digest([doc["policy"], self.rules, self.chosen])
        self.ids, self.titles, self.keys = {}, set(), set()
        self.history, self.anchors, self.cases = {}, {}, {}
        self.bought, self.symbols, self.securities = set(), {}, {}
        self.gaps, self.audit = [], []

    def _reset(self, reason):
        self.history.clear()
        # Retain pre-catalyst price anchors so an outage cannot erase a prior run-up.
        self.book.cancel(reason)
        self.book.record(reason, inspect_positions=list(self.book.positions))

    def apply(self, event):
        require(type(event) is dict, "expected journal event")
        b = self.book
        self.binding = digest([self.binding, event])
        kind = event.get("type")
        if kind == "signal":
            b.advance(event.get("at"))
            raw = dict(event)
            require("context" in raw, "missing context")
            context = raw.pop("context")
            self._signal(raw, context)
        else:
            b.apply(event)
            if kind == "correction":
                self.keys.add(event["event_key"])
                self.ids[event["article_id"]] = None
                self._reset("CORRECTION_RESET")
            elif kind == "gap":
                self._reset("GAP_RESET")
                if not self.gaps or self.gaps[-1]["end_at"]:
                    self.gaps.append(dict(start_at=iso(b.clock), end_at=None))
            elif kind == "ready" and self.gaps and not self.gaps[-1]["end_at"]:
                require(b.clock > instant(self.gaps[-1]["start_at"]), "empty gap")
                self.gaps[-1]["end_at"] = iso(b.clock)
            elif kind == "quote":
                self.bought.update(pos["security_id"] for pos in b.positions.values())
        require(b.remaining() >= 0, "budget exceeded")

    def _signal(self, e, c):
        b = self.book
        a = e.get("article")
        pub, received = tape_event(a)
        # Evaluate market eligibility with the original policy independently of outstanding reservations.
        probe = _Session(b.policy)
        probe.ready_since = b.ready_since
        probe.apply(e)
        result = probe.log[-1]
        aid, key, sid, symbol = a["article_id"], e["event_key"], e["security_id"], e["symbol"]
        text = " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", a["title"]).casefold()))
        require(text, "empty headline")
        row = dict(at=iso(b.clock), event_key=key, symbol=symbol, security_id=sid, article_id=aid,
                   published_at=iso(pub), received_at=iso(received), market_check=result["status"])
        self.audit.append(row)
        identity = (a["title"], pub, sid, symbol, key)
        if a["action"] in ("updated", "deleted") or self.ids.get(aid, identity) != identity:
            self.ids[aid] = None
            self.keys.add(key)
            self._reset("CORRECTION_RESET")
            return row.update(status="CORRECTION")
        duplicate = aid in self.ids or key in self.keys or (sid, text) in self.titles
        self.ids[aid] = identity
        self.keys.add(key)
        self.titles.add((sid, text))
        _context(c, received, b.clock)
        if not c["issuer_verified"] or c["instrument"] != "common_stock":
            return row.update(status="UNVERIFIED_OR_NOT_COMMON_STOCK")
        require(self.securities.setdefault(symbol, sid) == sid and self.symbols.setdefault(sid, symbol) == symbol,
                "ambiguous security mapping")
        topic = (sid, c["topic"])
        exclusion = _screen(c, text, e["catalyst"])
        row.update(evidence=c["evidence"], topic=c["topic"], origin=c["origin"], analyst=c["analyst"],
                   rating=c["rating"], target=c["target"], screen=exclusion or "CLEAR")
        if exclusion in ("ADVERSE_OR_CONFLICTING", "RECHECK_DIRECTION"):
            self.history = {k: v for k, v in self.history.items() if k[0] != sid}
            b.cancel("CONFLICT_RESET", lambda order: order["security_id"] == sid)
            b.record("CONFLICT_CHECK", security_id=sid, event_key=key,
                     inspect_positions=[k for k, pos in b.positions.items() if pos["security_id"] == sid])
        if duplicate:
            return row.update(status="DUPLICATE")
        if result["status"] == "STALE_OR_TOO_LATE" and (
                b.clock < pub + timedelta(seconds=b.policy["max_age_s"]) and b.clock < b.end):
            # The full holding period cannot fit. Retain only a diagnostic observation.
            row["observation_only"] = True
        elif result["status"] != "PAPER_BUY_REQUEST":
            return row.update(status=result["status"])
        if instant(e["quote"]["at"]) < max(instant(c["assessed_at"]), instant(e["eligibility_at"])):
            return row.update(status="QUOTE_BEFORE_REVIEW")
        tone = signed_score(e["score"], a, b.policy)
        row.update(score=float(tone), scored_at=e["score"]["scored_at"], quote_at=e["quote"]["at"],
                   ask_cents=e["quote"]["ask_cents"], ask_milli=e["quote"]["ask_milli"],
                   bid_cents=e["quote"]["bid_cents"], bid_milli=e["quote"]["bid_milli"])
        case = self.cases.setdefault(topic, dict(case_id=digest([b.policy["task"], topic]), symbol=symbol,
                                                security_id=sid, anchor_at=iso(b.clock),
                                                decisions=dict.fromkeys(self.rules)))
        baseline = self.anchors.setdefault(topic, e["reference_cents"])
        moved = b.entry_block(e["quote"], baseline)
        current = dict(key=key, time=b.clock, receipt=received, analyst=c["analyst"], tone=tone, origin=c["origin"],
                       evidence=c["evidence"])
        history = self.history.setdefault(topic, [])
        row.update(case_id=case["case_id"], rules={}, anchor_reference_cents=baseline)
        triggers = set()
        for name, rule in self.rules.items():
            if rule["mode"] != "control" and (exclusion or moved):
                reason, support = exclusion or moved, []
            else:
                reason, support = _match(rule, current, history)
                if reason != "WAITING":
                    triggers.add(name)
                    if case["decisions"][name] is None:
                        case["decisions"][name] = iso(b.clock)
            row["rules"][name] = dict(reason=reason, corroborated_by=support)
        if not exclusion and not moved:
            history.append(current)
        if self.chosen not in triggers:
            return row.update(status=row["rules"][self.chosen]["reason"])
        if row.get("observation_only"):
            return row.update(status="INSUFFICIENT_HOLD_WINDOW")
        if sid in self.bought:
            return row.update(status="DAILY_ENTRY_LIMIT")
        b.signal(e)
        logged = b.log[-1]
        row.update(status=logged["status"])
        if logged["status"] == "PAPER_BUY_REQUEST":
            # Bind approval to this rule and its entire evidence prefix, including the first report.
            original = logged["proposal"]
            ticket = digest([self.binding, original])
            b.pending[ticket] = b.pending.pop(original)
            logged.update(proposal=ticket, rule=self.chosen, evidence=c["evidence"],
                          confirmation=row["rules"][self.chosen], case_id=case["case_id"])
            row["proposal"] = ticket


def compare(doc):
    run = _Comparison(doc)
    for event in doc["events"]:
        run.apply(event)
    b = run.book
    return dict(mode="paper", execution_authorized=False, modeled_costs=0, journal_sha256=digest(doc),
                task=b.policy["task"], paper_rule=run.chosen, as_of=iso(b.clock), cases=list(run.cases.values()),
                signal_audit=run.audit, gaps=run.gaps, accepting_news=b.ready_since is not None and b.clock < b.end,
                spent_cents=b.spent, remaining_cents=b.remaining(), reserved_cents=sum(
                    x["reserved_cents"] for x in b.pending.values()), realized_pnl_cents=b.realized,
                pending=b.pending, open_positions=b.positions, log=b.log,
                overdue=[k for k, v in b.positions.items() if instant(v["exit_due"]) <= b.clock])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["compare"])
    parser.add_argument("journal", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(strict_load(args.journal.read_bytes())), indent=2, allow_nan=False))
