"""Join supplied UTF-8 CSV texts for the desk workflows. Labels never name local paths."""
import csv
from datetime import date
from decimal import Context, Decimal, localcontext
from io import StringIO
import re

from desk_markets import EvidenceGap
from quant_data_contracts import day, instant, require
from research_calendar import archived_grid, research_zone

HEADERS = {
    "directory": "id ticker divisor",
    "sessions": "day bell end stamp receipt",
    "tape": "id day open high low close adj volume",
    "reports": "issuer accn filed accepted form",
    "ledger": "issuer accn tag unit multiplier begin end amount",
}
ROLES = {frozenset(columns.split()): key for key, columns in HEADERS.items()}


def _read(files, expected):
    require(type(files) is dict and files, "CSV_TEXTS_REQUIRED")
    tables = {}
    for text in files.values():
        require(type(text) is str and "\x00" not in text, "CSV_TEXTS_REQUIRED")
        rows = csv.reader(StringIO(text.removeprefix("\ufeff"), newline=""), strict=True)
        try:
            header = next(rows, [])
            role = ROLES.get(frozenset(header))
            require(role in expected and len(header) == len(set(header)), "INVALID_CSV_HEADER")
            require(role == "tape" or role not in tables, "DUPLICATE_CSV_TABLE")
            table = tables.setdefault(role, [])
            for row in rows:
                require(len(row) == len(header), "INVALID_CSV_ROW")
                table.append(dict(zip(header, row)))
        except csv.Error as exc:
            raise ValueError("INVALID_CSV_SYNTAX") from exc
    require(tables.keys() == expected, "MISSING_CSV_TABLE")
    return tables


def _number(s):
    require(re.fullmatch(r"-?[0-9]{1,24}(?:\.[0-9]{1,24})?", s), "INVALID_CSV_NUMBER")
    return Decimal(s)


def _scale(s):
    x = _number(s)
    require(x > 0 and x.normalize().as_tuple().digits == (1,), "POWER_OF_TEN_REQUIRED")
    return x


def _filings(job, tables):
    issuer, concept = job["cik"], job["concept"]
    require(re.fullmatch("[0-9]{10}", issuer), "TEN_DIGIT_CIK_REQUIRED")
    zone = research_zone("America/New_York")
    cutoff = instant(job["as_of"]).astimezone(zone).date().isoformat()
    # Normalize neither identifiers nor revisions. Reject non-ASCII lookalikes.
    for table in ("reports", "ledger"):
        for row in tables[table]:
            require(re.fullmatch("[0-9]{10}", row["issuer"]), "TEN_DIGIT_CIK_REQUIRED")
            require(re.fullmatch("[0-9]{10}-[0-9]{2}-[0-9]{6}", row["accn"]), "ACCESSION_INVALID")
    reports = {}
    for r in tables["reports"]:
        if r["issuer"] == issuer:
            require(r["accn"] not in reports, "AMBIGUOUS_REPORT")
            reports[r["accn"]] = r
    facts = []
    for r in tables["ledger"]:
        if (r["issuer"], r["tag"], r["unit"]) != (issuer, concept, "USD"):
            continue
        report = reports.get(r["accn"])
        require(report is not None, "UNMATCHED_FILING")
        filed = day(report["filed"])
        if filed >= cutoff or report["form"] not in ("10-K", "10-K/A"):
            continue
        start, end = day(r["begin"]), day(r["end"])
        require(start <= end <= filed, "INVALID_FILING_DATES")
        if not 350 <= (date.fromisoformat(end) - date.fromisoformat(start)).days + 1 <= 380:
            continue
        # Acceptance cannot accelerate the filing-date rule. Contradictions invalidate it.
        if report["accepted"]:
            accepted = instant(report["accepted"]).astimezone(zone).date().isoformat()
            require(accepted <= filed, "ACCEPTANCE_AFTER_FILING_DATE")
            require(end <= accepted, "ACCEPTANCE_BEFORE_PERIOD_END")
        value = _number(r["amount"]) * _scale(r["multiplier"])
        require(abs(value) < 2**53 and Decimal(str(float(value))) == value, "CHECK_REVENUE_PRECISION")
        facts.append(dict(form=report["form"], filed=filed, accn=r["accn"],
                          start=start, end=end, val=float(value)))
    return dict(job, payload={"cik": issuer,
                              "facts": {"us-gaap": {concept: {"units": {"USD": facts}}}}})


def _session(s):
    require(re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", s), "EXPECTED_MM_DD_YYYY")
    return day(s[6:] + "-" + s[:2] + "-" + s[3:5])


def _symbols(job):
    workflow = job["workflow"]
    if workflow == "risk":
        require(type(job["weights"]) is dict, "WEIGHTS_REQUIRED")
        symbols = list(job["weights"])
    elif workflow == "crossover":
        symbols = [job["symbol"]]
    elif workflow == "factors":
        symbols = [job["asset"], job.get("market", "SPY"), job.get("growth", "VUG")]
    else:
        candidates = job.pop("candidates")
        require(type(candidates) is list and candidates, "CANDIDATE_LIST_REQUIRED")
        symbols = [job.get("market", "SPY"), *candidates]
    require(symbols and len(symbols) == len(set(symbols)), "DISTINCT_SYMBOLS_REQUIRED")
    return symbols


def _bar(symbol, session, clock, row, divisor):
    if row is None or any(row[k] in ("", "NA") for k in ("open", "high", "low", "close", "adj", "volume")):
        raise EvidenceGap("INCOMPLETE_BAR", f"The {symbol} bar on {session} is incomplete. "
                          "Verify the full range, adjusted price and volume before modeling fills.")
    op, hi, lo, cl, adj, vol = (_number(row[k]) for k in ("open", "high", "low", "close", "adj", "volume"))
    require(0 < lo <= min(op, cl) <= max(op, cl) <= hi and adj > 0 and vol > 0, "INVALID_OHLC_OR_VOLUME")
    # Exact decimal closes drive crossings in the existing replay.
    require(Decimal(str(float(adj / divisor))) == adj / divisor, "CHECK_CLOSE_PRECISION")
    ratio = adj / cl / divisor
    return dict(timestamp=clock["stamp"], session_open=clock["bell"], session_close=clock["end"],
                available_at=clock["receipt"], open=float(op * ratio), high=float(hi * ratio),
                low=float(lo * ratio), close=float(adj / divisor), volume=float(vol))


def _prices(job, tables):
    zone = research_zone("America/New_York")
    start = day(job.pop("start"))
    replay = job["workflow"] == "crossover"
    end = instant(job["as_of"]).astimezone(zone).date().isoformat() if replay else day(job["cutoff"])
    symbols = _symbols(job)
    by_symbol, ids = {}, set()
    for r in tables["directory"]:
        key, ticker = r["id"], r["ticker"]
        require(key and key.strip() == key and key not in ids and ticker not in by_symbol and
                re.fullmatch("[A-Z][A-Z0-9.-]{0,15}", ticker), "AMBIGUOUS_DIRECTORY")
        by_symbol[ticker] = (key, _scale(r["divisor"]))
        ids.add(key)
    require(set(symbols) <= by_symbol.keys(), "UNKNOWN_SYMBOL")
    official = {s[:10]: s.split()[1:] for s in archived_grid()["sessions"]}
    clocks = {}
    for r in tables["sessions"]:
        d = _session(r["day"])
        if start <= d <= end:
            require(d not in clocks, "DUPLICATE_SESSION")
            op, cl, stamp, receipt = (instant(r[k]) for k in ("bell", "end", "stamp", "receipt"))
            require(op < cl and all(t.astimezone(zone).date().isoformat() == d for t in (op, cl)),
                    "INVALID_SESSION_CLOCK")
            if not stamp == receipt == cl:
                raise EvidenceGap("SESSION_AVAILABILITY_MISMATCH", f"The timestamp or receipt for {d} "
                                  "differs from the close. Verify availability before using the observation.")
            if d in official:
                require([op, cl] == [instant(f"{d}T{hm}:00Z") for hm in official[d]],
                        "OFFICIAL_SESSION_CLOCK_MISMATCH")
            clocks[d] = r
    require(start <= end and start in clocks and end in clocks, "SESSION_ENDPOINTS_REQUIRED")
    days = sorted(clocks)
    marks = {}
    for row in tables["tape"]:
        d = _session(row["day"])
        if start <= d <= end:
            key = row["id"], d
            require(row["id"] in ids and d in clocks, "UNMATCHED_TAPE_ROW")
            require(key not in marks, "DUPLICATE_TAPE_ROW")
            marks[key] = row
    if replay:
        symbol = job["symbol"]
        identifier, divisor = by_symbol[symbol]
        bars = [_bar(symbol, d, clocks[d], marks.get((identifier, d)), divisor) for d in days]
        return dict(job, bars=bars, sessions=days)
    closes = {}
    for symbol in symbols:
        identifier, divisor = by_symbol[symbol]
        series = []
        for d in days:
            mark = marks.get((identifier, d), {}).get("adj")
            series.append(None if mark in (None, "", "NA") else _number(mark) / divisor)
        closes[symbol] = series
    return dict(job, closes=closes, dates=days, sessions=days)


def prepare(job):
    """Build the existing job from one strict export family without mutating the request."""
    job = dict(job)
    require(job.keys().isdisjoint({"payload", "dates", "closes", "sessions", "bars"}),
            "MIXED_RAW_AND_PREPARED_INPUTS")
    files = job.pop("files")
    with localcontext(Context(prec=80)):
        if job["workflow"] == "revenue":
            return _filings(job, _read(files, {"reports", "ledger"}))
        return _prices(job, _read(files, {"directory", "sessions", "tape"}))
