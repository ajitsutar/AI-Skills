"""Import bounded, hash-pinned historical slices. Offline research only."""
import argparse
from collections import defaultdict
from datetime import datetime
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re

from historical_coverage import day, interval, witnesses
from point_in_time_data import strict_load, timestamp


LIMIT = 64 * 1024 * 1024
ROLES = ("observed", "later_observation", "experimental")
BASES = ("raw", "split_adjusted", "distribution_adjusted")


def require(test, reason):
    if not test:
        raise ValueError(reason)


def fields(row, names):
    require(type(row) is dict and set(row) == set(names.split()), "unexpected or missing fields")


def label(value):
    require(type(value) is str and value.strip() == value and value.isprintable() and value,
            "missing or malformed identity")
    return value


def instant(value):
    return datetime.fromisoformat(timestamp(value).replace("Z", "+00:00"))


def number(x, minimum=0, maximum=1e30):
    require(type(x) in (int, float) and minimum <= x <= maximum and math.isfinite(x),
            "invalid numeric value")
    return x


def positive(x):
    require(number(x) >= 1e-30, "positive value required")
    return x


def review(items):
    require(witnesses(items), "source witness required")
    for item in items:
        fields(item, "ref sha256")
        label(item["ref"])


def verify_copy(original, retained, expected_bytes, expected_sha256):
    """Read two independent binary streams in full. Never deletes or authorizes cleanup."""
    require(original is not retained and type(expected_bytes) is int and expected_bytes > 0,
            "two streams and nonzero byte count required")
    for stream in (original, retained):
        stream.seek(0)
        digest = hashlib.sha256()
        size = 0
        while True:
            block = stream.read(1024 * 1024)
            if block == b"":
                break
            require(type(block) is bytes and bool(block), "binary stream required")
            size += len(block)
            require(size <= expected_bytes, "size mismatch")
            digest.update(block)
        require(size == expected_bytes and digest.hexdigest() == expected_sha256, "content mismatch")
    return dict(bytes_verified=expected_bytes, sha256=expected_sha256, cleanup_authorized=False)


def _episodes(rows):
    episodes, classes, securities = {}, {}, {}
    windows = defaultdict(list)
    for row in rows:
        fields(row, "episode security_id issuer_id share_class_id symbol start_inclusive "
                    "end_exclusive reviewed evidence")
        require(row["reviewed"] is True, "unreviewed episode")
        review(row["evidence"])
        ep, sid = label(row["episode"]), label(row["security_id"])
        symbol = label(row["symbol"])
        require(re.fullmatch(r"[A-Z][A-Z0-9.-]{0,31}", symbol), "canonical symbol required")
        identity = label(row["issuer_id"]), label(row["share_class_id"])
        require(ep not in episodes and classes.setdefault(sid, identity) == identity
                and securities.setdefault(identity, sid) == sid, "ambiguous security identity")
        episodes[ep] = row
        for field in ("security_id", "symbol"):
            windows[(field, row[field])].append(interval(row))
    for spans in windows.values():
        spans.sort()
        require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "overlapping episodes")
    require(episodes, "missing episodes")
    return episodes


def _names(contract):
    fields(contract, "schema_version as_of calendar_reviewed calendar_evidence sessions episodes layers")
    require(type(contract["schema_version"]) is int and contract["schema_version"] == 1,
            "schema version required")
    layers = contract["layers"]
    require(type(layers) is list and 0 < len(layers) <= 128, "bounded partition list required")
    names = []
    for layer in layers:
        fields(layer, "name role provider source vintage_at basis sha256 rows anchor")
        name = label(layer["name"])
        require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,95}\.jsonl\.gz", name)
                and name not in names, "unique portable member name required")
        names.append(name)
    return names


def load_layers(contract, members, *, experimental=False):
    """Validate the exact compressed member map and return disjoint, unstitched series."""
    names = _names(contract)
    require(type(experimental) is bool and set(members) == set(names), "member set or opt-in mismatch")
    require(all(type(x) is bytes for x in members.values()) and sum(map(len, members.values())) <= LIMIT,
            "compressed input limit")
    cutoff = instant(contract["as_of"])
    require(contract["calendar_reviewed"] is True, "reviewed calendar required")
    review(contract["calendar_evidence"])
    grid = {}
    prior = None
    for entry in contract["sessions"]:
        fields(entry, "date close_at")
        d, close = day(entry["date"]), instant(entry["close_at"])
        require(close.date().isoformat() == d and (prior is None or close > prior) and d not in grid,
                "ordered unique US sessions required")
        grid[d] = (len(grid), close)
        prior = close
    require(grid, "empty calendar")
    episodes = _episodes(contract["episodes"])
    seen = set()
    remaining = LIMIT
    by_role = {role: [] for role in ROLES}
    omitted = 0
    for layer in contract["layers"]:
        name, role, basis = layer["name"], layer["role"], layer["basis"]
        require(role in ROLES and basis in BASES, "unknown role or basis")
        label(layer["provider"])
        review([layer["source"]])
        vintage = instant(layer["vintage_at"])
        if role == "experimental":
            require(day(layer["anchor"]) in grid and basis == "distribution_adjusted", "anchor required")
        else:
            require(layer["anchor"] is None, "unexpected estimate anchor")
        raw = members[name]
        require(hashlib.sha256(raw).hexdigest() == layer["sha256"], "partition hash mismatch")
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
            expanded = stream.read(remaining + 1)
        remaining -= len(expanded)
        require(remaining >= 0, "expanded input limit")
        lines = expanded.decode("utf-8").splitlines()
        require(type(layer["rows"]) is int and len(lines) == layer["rows"] > 0, "row count mismatch")
        series = defaultdict(list)
        for line in lines:
            row = strict_load(line)
            fields(row, "layer role security_id episode symbol date available_at level transition_evidence transition_available_at")
            require(row["layer"] == name and row["role"] == role, "partition or role conflict")
            ep = episodes.get(label(row["episode"]))
            d = day(row["date"])
            require(ep and ep["security_id"] == row["security_id"] and ep["symbol"] == row["symbol"]
                    and ep["start_inclusive"] <= d < ep["end_exclusive"] and d in grid,
                    "unmatched symbol episode or session")
            key = (role, row["security_id"], d)
            require(key not in seen, "duplicate security day in layer role")
            seen.add(key)
            positive(row["level"])
            available = instant(row["available_at"])
            require(grid[d][1] <= available and grid[d][1] <= vintage, "level predates close")
            require(role != "observed" or max(available, vintage) <= cutoff, "post-cutoff observation")
            if row["transition_evidence"] != []:
                review(row["transition_evidence"])
                transition = instant(row["transition_available_at"])
                require(transition >= grid[d][1] and (role != "observed" or transition <= cutoff),
                        "invalid transition availability")
            else:
                require(row["transition_available_at"] is None, "unexpected transition availability")
            series[row["episode"]].append(row)
        for rows in series.values():
            rows.sort(key=lambda r: r["date"])
            if role == "experimental":
                anchor = layer["anchor"]
                require(rows[-1]["date"] == anchor, "inconsistent anchor")
                if not experimental:
                    omitted += len(rows)
                    continue
            previous = None
            clock = vintage
            if role == "experimental":
                for record in rows:
                    clock = max(clock, instant(record["available_at"]))
                    if record["transition_evidence"]:
                        clock = max(clock, instant(record["transition_available_at"]))
            for row in rows:
                reason = None
                if previous is None:
                    reason = "SEGMENT_START"
                elif grid[row["date"]][0] != grid[previous["date"]][0] + 1:
                    reason = "NONCONSECUTIVE"
                elif not row["transition_evidence"]:
                    reason = "UNREVIEWED_EDGE"
                effective = max(instant(row["available_at"]), clock)
                change = change_at = None
                if not reason:
                    change = row["level"] / previous["level"] - 1
                    require(change > -1, "ratio underflow")
                    change_at = max(effective, instant(previous["available_at"]),
                                    instant(row["transition_available_at"])).isoformat()
                by_role[role].append(dict(row, change_fraction=change, blocked=reason,
                                          change_available_at=change_at, effective_at=effective.isoformat()))
                previous = row
    return dict(layers=by_role, metadata=contract, omitted_estimates=omitted,
                point_in_time_certified=False, execution_authorized=False)


def _panel(panel, basis):
    fields(panel, "security_id episode provider role source vintage_at basis bars")
    for field in ("security_id", "episode", "provider"):
        label(panel[field])
    review([panel["source"]])
    vintage = instant(panel["vintage_at"])
    require(panel["role"] in ROLES[:2] and panel["basis"] == basis, "incompatible panel")
    bars = {}
    for bar in panel["bars"]:
        if basis == "raw":
            fields(bar, "date open high low close volume")
            o, h, low, c, _ = (positive(bar[k]) for k in ("open", "high", "low", "close", "volume"))
            require(low <= min(o, c) <= max(o, c) <= h, "invalid OHLC")
        else:
            fields(bar, "date level")
            positive(bar["level"])
        d = day(bar["date"])
        require(d not in bars and d <= vintage.date().isoformat(), "duplicate or future bar")
        bars[d] = bar
    require(bars, "empty panel")
    return bars


def _distinct(a, b):
    require(all(a[k] == b[k] for k in ("security_id", "episode"))
            and a["provider"].casefold() != b["provider"].casefold()
            and a["source"]["ref"] != b["source"]["ref"]
            and a["source"]["sha256"] != b["source"]["sha256"], "distinct controls for same episode required")


def check_overlap(candidate, reference, *, price_tolerance, volume_tolerance, min_dates, scale=1):
    """Compare every preselected raw bar. The declared scale acts only on candidate prices."""
    a, b = _panel(candidate, "raw"), _panel(reference, "raw")
    _distinct(candidate, reference)
    require(type(min_dates) is int and min_dates >= 2 and len(a) >= min_dates and a.keys() == b.keys(),
            "insufficient or unmatched controls")
    positive(scale)
    for tolerance in (price_tolerance, volume_tolerance):
        number(tolerance, 0, 0.1)
    for bars in (a, b):
        for column in ("close", "volume"):
            require(len({r[column] for r in bars.values()}) > 1, "constant controls")
    failures = []
    for d in sorted(a):
        for k in ("open", "high", "low", "close", "volume"):
            volume = k == "volume"
            error = abs(a[d][k] * (1 if volume else scale) / b[d][k] - 1)
            if error > (volume_tolerance if volume else price_tolerance):
                failures.append(dict(date=d, field=k, relative_error=error))
    return dict(dates=len(a), discrepancies=failures, within_tolerance=not failures,
                identity_certified=False)


def reconstruct(raw, sessions, actions, *, control=None, tolerance=0.001):
    """Experimental backward factors for one reviewed run. Never counts as an observation."""
    bars = _panel(raw, "raw")
    require([day(d) for d in sessions] == sorted(bars) and len(bars) >= 2,
            "consecutive session run required")
    number(tolerance, 0, 0.05)
    ledger = {}
    for row in actions:
        fields(row, "date security_id episode cash split evidence")
        d = day(row["date"])
        require(d not in ledger and all(row[k] == raw[k] for k in ("security_id", "episode")),
                "ambiguous action")
        review(row["evidence"])
        ledger[d] = row
    require(sorted(ledger) == sessions[1:], "one explicit action state per transition required")
    factor, anchor = 1.0, sessions[-1]
    levels = {anchor: bars[anchor]["close"]}
    for before, after in zip(reversed(sessions[:-1]), reversed(sessions[1:])):
        row = ledger[after]
        prior = bars[before]["close"]
        split = positive(row["split"])
        cash = number(row["cash"], 0, 0.15 * prior)
        require(split == 1 or cash == 0, "simultaneous actions require separate review")
        jump = bars[after]["open"] / prior
        corrected = abs(jump * split / (1 - cash / prior) - 1)
        if split != 1:
            require(abs(jump - 1) >= 0.05 and corrected <= 0.12 and corrected < abs(jump - 1), "split not supported by open")
        else:
            require(corrected <= 0.35, "opening discontinuity")
        factor = positive(factor * (1 - cash / prior) / split)
        levels[before] = positive(prior * factor)
    errors = {}
    if control is not None:
        comparison = _panel(control, "distribution_adjusted")
        _distinct(raw, control)
        require(comparison.keys() <= bars.keys(), "off-run control")
        for a, b in zip(sessions, sessions[1:]):
            if a in comparison and b in comparison:
                expected = comparison[b]["level"] / comparison[a]["level"]
                errors[b] = abs((levels[b] / levels[a]) / expected - 1)
    largest = max(errors.values(), default=None)
    status = ("UNTESTED" if largest is None else "DISAGREEMENT" if largest > tolerance else
              "PARTIAL" if len(errors) < len(sessions) - 1 else "WITHIN_TOLERANCE")
    return dict(role="experimental", anchor=anchor, episode=raw["episode"], security_id=raw["security_id"],
                comparison=status, relative_errors=errors, max_error=largest, levels=levels,
                execution_authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--experimental", action="store_true")
    args = parser.parse_args()
    with args.contract.open("rb") as file:
        raw = file.read(1024 * 1024 + 1)
    require(len(raw) <= 1024 * 1024, "manifest size limit")
    contract = strict_load(raw.decode("utf-8"))
    members = {}
    left = LIMIT
    for name in _names(contract):
        path = args.contract.parent / name
        require(path.is_file() and not path.is_symlink(), "ordinary sibling file required")
        with path.open("rb") as file:
            members[name] = file.read(left + 1)
        left -= len(members[name])
        require(left >= 0, "compressed input limit")
    result = load_layers(contract, members, experimental=args.experimental)
    result["contract_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
