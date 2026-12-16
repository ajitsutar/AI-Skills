"""Independent, offline research tools for decision dates and portfolio turnover."""
import argparse
from calendar import monthrange
from datetime import date, timedelta
from decimal import DecimalException
from hashlib import sha256
import json
from pathlib import Path

from allocation_check import fields, identifier
from handoff_report import strict_json
from institutional_acceptance import MAX_BYTES
from portfolio_methods import _count, _number
from quant_data_contracts import day, require, text
from research_calendar import archived_grid, archived_sessions
from trading_calendar import sessions as session_lookup


def _sessions(first, last):
    archive = archived_grid()
    if archive["start"] <= first and last <= archive["end"]:
        rows = archived_sessions(first, last, "XNYS", None)
    else:
        rows = session_lookup(first, last)
    return [r["date"] for r in rows]


def _dates(doc):
    method = doc["method"]
    extra = {"session-phase": "", "month-phase": " offset", "week-phase": " weekday holiday"}
    fields(doc, "method source as_of sessions every phase" + extra[method])
    grid = doc["sessions"]
    require(type(grid) is list and 1 <= len(grid) <= 3000, "SESSION_GRID_REQUIRED")
    start, end = date.fromisoformat(day(grid[0])), date.fromisoformat(doc["as_of"])
    require(1900 <= start.year <= end.year <= 2200 and 0 <= (end - start).days <= 5000,
            "INVALID_SESSION_RANGE")
    every = _count(doc["every"], 3000)
    phase = _count(doc["phase"], every - 1, 0)
    # Pad partial periods with calendar dates only. No future observations enter the result.
    first, last = start, end
    if method == "month-phase":
        first = start.replace(day=1)
        last = end.replace(day=monthrange(end.year, end.month)[1])
    elif method == "week-phase":
        first = start - timedelta(days=start.weekday())
        last = end + timedelta(days=4 - end.weekday())
    require(grid[-1] == doc["as_of"], "WRONG_END")
    entire = _sessions(first.isoformat(), last.isoformat())
    require([d for d in entire if grid[0] <= d <= doc["as_of"]] == grid,
            "XNYS_SESSION_GAP_OR_INVALID_DATE")
    chosen, skipped = [], []
    if method == "session-phase":
        chosen = grid[phase::every]
    elif method == "month-phase":
        offset = _count(doc["offset"], 30, 0)
        months = {}
        for d in entire:
            months.setdefault(d[:7], []).append(d)
        for key, dates in months.items():
            year, month = map(int, key.split("-"))
            number = 12 * (year - start.year) + month - start.month
            if number % every != phase:
                continue
            if offset >= len(dates):
                skipped.append(key)
            elif grid[0] <= dates[-offset-1] <= doc["as_of"]:
                chosen.append(dates[-offset-1])
    else:
        weekday = _count(doc["weekday"], 4, 0)
        holiday = doc["holiday"]
        require(holiday in ("previous", "next", "skip"), "UNKNOWN_HOLIDAY_RULE")
        available = set(entire)
        for number in range(phase, (last - first).days // 7 + 1, every):
            monday = first + timedelta(weeks=number)
            wanted = monday + timedelta(days=weekday)
            candidate = wanted
            while candidate.isoformat() not in available:
                if holiday == "skip":
                    candidate = None
                    break
                candidate += timedelta(days=-1 if holiday == "previous" else 1)
                if not monday <= candidate <= monday + timedelta(days=4):
                    candidate = None
                    break
            if candidate is None:
                skipped.append(wanted.isoformat())
            elif start <= candidate <= end:
                chosen.append(candidate.isoformat())
    return dict(exchange="XNYS", dates=chosen, skipped=skipped, count=len(chosen))


def _ids(values):
    require(type(values) is list and len(values) <= 10000, "ID_LIST_REQUIRED")
    ids = [identifier(v) for v in values]
    require(len(set(ids)) == len(ids), "DUPLICATE_ISSUER")
    return ids


def _retention(doc):
    fields(doc, "method source as_of ranked incumbents removed slots exit_rank")
    ranked, old, removed = (_ids(doc[k]) for k in ("ranked", "incumbents", "removed"))
    slots = _count(doc["slots"], 10000)
    exit_rank = _count(doc["exit_rank"], 10000, slots)
    require(len(old) <= slots, "INCUMBENTS_EXCEED_SLOTS")
    incumbents = set(old)
    require(incumbents - set(ranked) == set(removed), "RECONCILE_UNRANKED_INCUMBENTS")
    retained = [k for k in ranked[:exit_rank] if k in incumbents]
    kept = set(retained)
    added = [k for k in ranked if k not in kept][:slots - len(retained)]
    return dict(retained=retained, added=added, selected=retained + added,
                dropped=[k for k in old if k not in kept], removed=removed,
                unfilled=slots - len(retained) - len(added))


def _weights(items):
    require(type(items) is dict and 1 <= len(items) <= 10000, "WEIGHT_MAP_REQUIRED")
    weights = {identifier(k): _number(v) for k, v in items.items()}
    require(min(weights.values()) >= 0 and sum(weights.values()) == 1, "LONG_WEIGHTS_MUST_SUM_TO_ONE")
    return weights


def _band(doc):
    fields(doc, "method source as_of current target threshold destination")
    current, target = _weights(doc["current"]), _weights(doc["target"])
    threshold, destination = _number(doc["threshold"]), _number(doc["destination"])
    require(0 <= destination < threshold <= 1, "INVALID_DRIFT_BAND")
    keys = sorted(current.keys() | target.keys())
    gap = {k: current.get(k, 0) - target.get(k, 0) for k in keys}
    peak = max(map(abs, gap.values()))
    triggered = peak >= threshold
    # A common scaling factor preserves unit mass and convexity for partial resets.
    residual = destination / peak if triggered else 1
    weights = {k: target.get(k, 0) + residual * gap[k] for k in keys}
    return dict(triggered=triggered, max_drift=float(peak), resulting_drift=float(peak * residual),
                weights={k: float(w) for k, w in weights.items()},
                one_way_turnover=float((1 - residual) * sum(map(abs, gap.values())) / 2))


METHODS = {"session-phase": _dates, "month-phase": _dates, "week-phase": _dates,
           "rank-retention": _retention, "drift-band": _band}


def evaluate(request):
    require(type(request) is dict and type(request.get("method")) is str
            and request["method"] in METHODS, "UNKNOWN_REBALANCE_METHOD")
    method = request["method"]
    source = text(request.get("source"), "SOURCE_REQUIRED")
    require(source.isprintable(), "INVALID_SOURCE")
    as_of = day(request.get("as_of"))
    if method in ("rank-retention", "drift-band"):
        require(1900 <= int(as_of[:4]) <= 2200 and _sessions(as_of, as_of) == [as_of],
                "XNYS_SESSION_REQUIRED")
    return dict(status="RESEARCH_ONLY", method=method, as_of=as_of, source=source,
                execution_authorized=False, source_authenticity_verified=False,
                **METHODS[method](request))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    path = parser.parse_args().input
    try:
        require(path.is_file() and not path.is_symlink(), "REGULAR_REQUEST_FILE_REQUIRED")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "REQUEST_SIZE_LIMIT")
        result = evaluate(strict_json(raw))
        result["request_sha256"] = sha256(raw).hexdigest()
        print(json.dumps(result, allow_nan=False, sort_keys=True))
    except (ValueError, KeyError, TypeError, OSError, ImportError, DecimalException,
            ArithmeticError, RecursionError) as exc:
        print(json.dumps(dict(status="UNAVAILABLE", reason=str(exc), execution_authorized=False)))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
