"""Replay an ordered, private News-Driven Trading paper journal. No account or network access."""
import argparse
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
import re
from pathlib import Path

from point_in_time_data import strict_load, timestamp


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def shape(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "invalid fields")


def instant(value):
    return datetime.fromisoformat(timestamp(value).replace("Z", "+00:00"))


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def integer(x, minimum=1):
    require(type(x) is int and minimum <= x <= 10**12, "invalid integer")
    return x


def token(value, pattern=r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,95}"):
    require(isinstance(value, str) and re.fullmatch(pattern, value), "invalid identifier")
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def probability(x):
    require(type(x) in (float, int) and 0 <= x <= 1, "invalid probability")
    return Decimal(str(x))


def debit(price, units):
    # Price in cents, units in thousandths of a share. Never round an entry down.
    return (price * units + 999) // 1000


def validate(policy):
    shape(policy, "task mode start end settled_cents settled_at budget_cents order_cents increment_milli min_score "
                  "max_age_s quote_age_s reference_age_s max_spread_bps max_rise_bps "
                  "approval_s hold_s model_sha256")
    require(policy["mode"] == "paper", "paper only")
    token(policy["task"])
    token(policy["model_sha256"], r"[a-f0-9]{64}")
    require(probability(policy["min_score"]) > 0, "need positive score threshold")
    for k in ("budget_cents", "order_cents", "increment_milli", "max_age_s", "quote_age_s",
              "reference_age_s", "approval_s", "hold_s"):
        integer(policy[k])
    for k in ("max_spread_bps", "max_rise_bps"):
        integer(policy[k], 0)
    require(policy["order_cents"] <= policy["budget_cents"], "order exceeds budget")
    start, end = instant(policy["start"]), instant(policy["end"])
    require(instant(policy["settled_at"]) <= start and
            integer(policy["settled_cents"]) >= policy["budget_cents"], "insufficient opening settled funds")
    require(timedelta(0) < end-start <= timedelta(days=1), "one trading window required")
    require(all(policy[k] <= 86400 for k in ("max_age_s", "quote_age_s", "reference_age_s",
                                            "approval_s", "hold_s")), "invalid duration")
    return start, end


def quote(q, when, symbol, policy):
    shape(q, "at available_at symbol security_id observed bid_cents ask_cents bid_milli ask_milli executable")
    require(type(q["executable"]) is bool and q["symbol"] == symbol, "quote identity")
    for k in ("bid_cents", "ask_cents", "bid_milli", "ask_milli"):
        integer(q[k], 0)
    t = instant(q["at"])
    token(q["security_id"])
    require(q["observed"] is True, "observed quote required")
    require(t <= instant(q["available_at"]) <= when, "quote not yet available")
    bid, ask = q["bid_cents"], q["ask_cents"]
    ok = (q["executable"] and 0 < bid <= ask and min(q["bid_milli"], q["ask_milli"]) > 0
          and when-t <= timedelta(seconds=policy["quote_age_s"]))
    return t, ok


def tape_event(article):
    shape(article, "source article_id title published_at received_at action")
    require(article["source"] in ("benzinga", "instnews"), "unsupported feed")
    token(article["article_id"], r"[1-9][0-9]{0,19}")
    require(article["action"] in ("created", "observed", "unknown", "updated", "deleted"),
            "unknown action")
    title = article["title"]
    require(type(title) is str and title.strip() and len(title) <= 4096
            and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", title), "invalid title")
    pub, receipt = instant(article["published_at"]), instant(article["received_at"])
    require(pub <= receipt, "publication after receipt")
    return pub, receipt


def signed_score(score, article, policy):
    shape(score, "model_sha256 title_sha256 positive negative neutral scored_at")
    require(score["model_sha256"] == policy["model_sha256"], "different model")
    require(score["title_sha256"] == hashlib.sha256(article["title"].encode()).hexdigest(),
            "different title")
    pos, neg, neutral = [probability(score[k]) for k in ("positive", "negative", "neutral")]
    require(abs(pos + neg + neutral - 1) <= Decimal("0.000001"), "probabilities must sum to one")
    return pos - neg


class _Session:
    """Internal projection. The source of truth is the complete ordered journal."""

    def __init__(self, policy):
        self.start, self.end = validate(policy)
        self.policy = policy
        self.clock = self.start
        self.ready_since = None
        self.seen = set()
        self.titles = {}
        self.stories = set()
        self.pending = {}
        self.positions = {}
        self.log = []
        self.spent = self.realized = 0

    def record(self, status, **data):
        self.log.append(dict(at=iso(self.clock), status=status, **data))

    def remaining(self):
        return self.policy["budget_cents"] - self.spent - sum(
            x["reserved_cents"] for x in self.pending.values())

    def advance(self, at):
        t = instant(at)
        require(self.clock <= t <= self.end, "outside ordered session")
        self.clock = t
        for key, order in list(self.pending.items()):
            if t >= instant(order["expires_at"]):
                self.record("EXPIRED", proposal=key)
                del self.pending[key]

    def cancel(self, reason, affected=None):
        for key, order in list(self.pending.items()):
            if affected is None or affected(order):
                self.record(reason, proposal=key)
                del self.pending[key]

    def signal(self, e):
        shape(e, "type at article event_key symbol security_id catalyst eligible listed_at eligibility_at eligible_until "
                 "reference_at reference_available_at reference_cents score quote")
        p = self.policy
        a = e["article"]
        pub, received = tape_event(a)
        key = token(e["event_key"])
        aid = a["article_id"]
        symbol = token(e["symbol"], r"[A-Z][A-Z0-9.-]{0,14}")
        security = token(e["security_id"])
        catalyst = token(e["catalyst"])
        require(type(e["eligible"]) is bool and received <= self.clock, "bad eligibility or receipt")
        known = aid in self.seen or key in self.stories
        self.seen.add(aid)
        self.stories.add(key)
        meta = dict(symbol=symbol, security_id=security, article_id=aid, event_key=key, catalyst=catalyst)
        identity = (a["title"], symbol, security, pub)
        if self.titles.setdefault(aid, identity) != identity:
            return self.correct(aid, key)
        if a["action"] in ("updated", "deleted"):
            return self.correct(aid, key)
        if known:
            return self.record("DUPLICATE", **meta)
        if (a["source"], a["action"]) not in (("instnews", "observed"), ("benzinga", "created")):
            return self.record("UNVERIFIED_FIRST", **meta)
        if self.ready_since is None or pub <= self.ready_since:
            return self.record("GAP_OR_BACKLOG", **meta)
        if not e["eligible"] or e["score"] is None or e["quote"] is None:
            return self.record("INCOMPLETE_OR_INELIGIBLE", **meta)
        listed = instant(e["listed_at"])
        valid_until = instant(e["eligible_until"])
        if not (instant(e["eligibility_at"]) <= self.clock and listed <= pub <= self.clock < valid_until):
            return self.record("LISTING_OR_ELIGIBILITY", **meta)
        s = e["score"]
        tone = signed_score(s, a, p)
        scored = instant(s["scored_at"])
        require(received <= scored <= self.clock, "invalid score time")
        ref = integer(e["reference_cents"])
        reference_at = instant(e["reference_at"])
        require(listed <= reference_at <= instant(e["reference_available_at"]) < pub,
                "observed reference must predate publication")
        q = e["quote"]
        qt, ok = quote(q, self.clock, symbol, p)
        meta.update(score=float(tone), title_sha256=s["title_sha256"], published_at=iso(pub),
                    received_at=iso(received), scored_at=iso(scored), quote_at=iso(qt),
                    receipt_lag_s=(received-pub).total_seconds(), decision_age_s=(self.clock-pub).total_seconds())
        if tone < probability(p["min_score"]):
            return self.record("BELOW_THRESHOLD", **meta)
        if q["security_id"] != security or not ok or qt < scored or pub-reference_at > timedelta(seconds=p["reference_age_s"]):
            return self.record("INVALID_MARKET", **meta)
        block = self.entry_block(q, ref)
        if block:
            return self.record(block, **meta)
        expiry = min(pub + timedelta(seconds=p["max_age_s"]),
                     self.clock + timedelta(seconds=p["approval_s"]),
                     min(self.end, valid_until) - timedelta(seconds=p["hold_s"]))
        if expiry <= self.clock:
            return self.record("STALE_OR_TOO_LATE", **meta)
        if any(x["symbol"] == symbol or x["security_id"] == security for x in [*self.pending.values(), *self.positions.values()]):
            return self.record("ALREADY_EXPOSED", **meta)
        price = q["ask_cents"]
        step = p["increment_milli"]
        units = min(q["ask_milli"], min(self.remaining(), p["order_cents"]) * 1000 // price)
        units = units // step * step
        if not units:
            return self.record("NO_CAPACITY", **meta)
        order = dict(**meta, limit_cents=price, reference_cents=ref, quantity_milli=units,
                     reserved_cents=debit(price, units), expires_at=iso(expiry),
                     eligible_until=iso(valid_until), approved_at=None)
        ticket = digest([p, e, order])
        self.pending[ticket] = order
        self.record("PAPER_BUY_REQUEST", proposal=ticket, **order,
                    reasons=["eligible catalyst", "score passed", "timely quote", "within spread and rise limits"])

    def entry_block(self, q, ref):
        bid, ask = q["bid_cents"], q["ask_cents"]
        if (ask-bid)*20000 > self.policy["max_spread_bps"]*(ask+bid):
            return "WIDE_SPREAD"
        if (ask-ref)*10000 > ref*self.policy["max_rise_bps"]:
            return "ALREADY_MOVED"
        return None

    def correct(self, aid, key):
        self.seen.add(aid)
        self.stories.add(key)
        def affected(order):
            return order["article_id"] == aid or order["event_key"] == key
        self.cancel("REVOKED", affected)
        self.record("CORRECTION", article_id=aid, event_key=key,
                    inspect_positions=[k for k, v in self.positions.items() if affected(v)])

    def response(self, e):
        shape(e, "type at proposal")
        key = token(e["proposal"], r"[a-f0-9]{64}")
        order = self.pending.get(key)
        if not order or order["approved_at"] is not None:
            return self.record("IGNORED_RESPONSE", proposal=key)
        if e["type"] == "decline":
            del self.pending[key]
            return self.record("DECLINED", proposal=key)
        order["approved_at"] = iso(self.clock)
        self.record("AWAITING_NEW_QUOTE", proposal=key)

    def market(self, e):
        shape(e, "type at quote")
        q = e["quote"]
        require(type(q) is dict, "quote required")
        symbol = token(q.get("symbol"), r"[A-Z][A-Z0-9.-]{0,14}")
        qt, ok = quote(q, self.clock, symbol, self.policy)
        for key, pos in list(self.positions.items()):
            if symbol != pos["symbol"] or qt < instant(pos["exit_due"]):
                continue
            units = pos["quantity_milli"]
            if (not ok or q["bid_milli"] < units or q["security_id"] != pos["security_id"]
                    or self.clock >= instant(pos["eligible_until"])):
                self.record("UNRESOLVED_EXIT", proposal=key)
                continue
            proceeds = q["bid_cents"] * units // 1000
            pnl = proceeds - pos["cost_cents"]
            self.realized += pnl
            self.record("PAPER_SELL", proposal=key, symbol=symbol, bid_cents=q["bid_cents"],
                        quantity_milli=units, proceeds_cents=proceeds, pnl_cents=pnl)
            del self.positions[key]
        for key, order in list(self.pending.items()):
            if symbol != order["symbol"] or order["approved_at"] is None:
                continue
            if qt <= instant(order["approved_at"]):
                self.record("PRE_APPROVAL_QUOTE", proposal=key)
                continue
            del self.pending[key]
            ask = q["ask_cents"]
            step = self.policy["increment_milli"]
            units = min(order["quantity_milli"], q["ask_milli"]) // step * step
            if (not ok or q["security_id"] != order["security_id"] or ask > order["limit_cents"] or not units
                    or self.entry_block(q, order["reference_cents"])):
                self.record("NO_FILL", proposal=key)
                continue
            cost = debit(ask, units)
            require(cost <= order["reserved_cents"], "reservation exceeded")
            self.spent += cost
            pos = dict(symbol=symbol, quantity_milli=units, cost_cents=cost,
                       security_id=order["security_id"], eligible_until=order["eligible_until"],
                       event_key=order["event_key"], article_id=order["article_id"],
                       exit_due=iso(self.clock + timedelta(seconds=self.policy["hold_s"])))
            self.positions[key] = pos
            self.record("PAPER_BUY", proposal=key, ask_cents=ask,
                        cancelled_milli=order["quantity_milli"]-units, **pos)

    def apply(self, event):
        require(type(event) is dict, "journal entry required")
        self.advance(event.get("at"))
        op = event.get("type")
        if op in ("ready", "gap", "tick"):
            shape(event, "type at")
            if op == "ready":
                require(self.ready_since is None, "already ready")
                self.ready_since = self.clock
            elif op == "gap":
                self.ready_since = None
                self.cancel("GAP_CANCEL")
            self.record(op.upper())
        elif op == "correction":
            shape(event, "type at event_key article_id")
            self.correct(token(event["article_id"], r"[1-9][0-9]{0,19}"), token(event["event_key"]))
        elif op == "signal":
            self.signal(event)
        elif op in ("approve", "decline"):
            self.response(event)
        elif op == "quote":
            self.market(event)
        else:
            raise ValueError("unknown journal action")
        require(self.remaining() >= 0, "budget exceeded")


def prepare_signal(article, scorer, review, get_quote, now):
    """Use only trusted host callbacks. Run eligibility checks before model inference."""
    shape(review, "event_key symbol security_id catalyst eligible listed_at eligibility_at eligible_until "
                  "reference_at reference_available_at reference_cents")
    tape_event(article)
    score = market = None
    if review["eligible"] is True and article["action"] in ("observed", "created"):
        score = scorer.score(article["title"])
        market = get_quote(review["security_id"])
    return dict(type="signal", at=now(), article=article, score=score, quote=market, **review)


def replay(request):
    """Recompute the journal. Host owns durable appends, authorization and notification delivery."""
    shape(request, "policy events")
    require(type(request["events"]) is list, "ordered event list required")
    book = _Session(request["policy"])
    for event in request["events"]:
        book.apply(event)
    return dict(mode="paper", execution_authorized=False, task=book.policy["task"],
                journal_sha256=digest(request), as_of=iso(book.clock),
                accepting_news=book.ready_since is not None and book.clock < book.end,
                spent_cents=book.spent, reserved_cents=sum(x["reserved_cents"] for x in book.pending.values()),
                remaining_cents=book.remaining(), realized_pnl_cents=book.realized,
                pending=book.pending, open_positions=book.positions,
                overdue=[k for k, v in book.positions.items() if instant(v["exit_due"]) <= book.clock],
                log=book.log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["replay"])
    parser.add_argument("journal", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(strict_load(args.journal.read_bytes())), indent=2, allow_nan=False))
