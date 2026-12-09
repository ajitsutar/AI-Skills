"""Acquire or import a dated equity universe's Form 4 population and replay insider breadth."""
import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import sys

from evidence_storage import bounded_read, no_redirects, safe_path, sha
from form4_sources import LIMIT, Sources, json_bytes, read_json
from market_sources import _xml, parse as parse_market
from point_in_time_data import strict_load
from quant_data_contracts import day, instant, require, text
from research_calendar import research_zone
from sec_identity import parse as parse_identities

ROOT = Path(__file__).resolve().parents[1]
PROFILE = read_json(ROOT / "profiles/insider-net-breadth-v1.json")
ET = research_zone("America/New_York")
ACCESSION = re.compile(r"\d{10}-\d{2}-\d{6}\Z")
TICKERS = "company_tickers_exchange.json"
DIRECTORY_URL = "https://www.sec.gov/files/" + TICKERS


def cik(value):
    require(type(value) in (str, int) and re.fullmatch(r"[0-9]{1,10}", str(value)) and int(value) > 0,
            "INVALID_ISSUER_OR_OWNER_CIK")
    return str(int(value))


def title(value):
    return " ".join(text(value, "SECURITY_TITLE_REQUIRED").casefold().split())


def local_date(iso):
    return instant(iso).astimezone(ET).date()


def resolve_members(request, sources, cutoff):
    population = request["members"]
    require(isinstance(population, list) and 0 < len(population) <= 10000, "BOUNDED_NONEMPTY_UNIVERSE_REQUIRED")
    by_symbol, title_map = {}, {}
    for row in population:
        require(isinstance(row, dict) and {"symbol","security_titles"} <= row.keys() and
                not set(row) - {"symbol","issuer_cik","identity_on","security_titles","excluded_security_titles"}, "INVALID_MEMBER")
        symbol = row["symbol"]
        require(isinstance(symbol, str) and re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,31}", symbol) and
                symbol not in by_symbol, "INVALID_OR_DUPLICATE_SYMBOL")
        titles = row["security_titles"]
        require(isinstance(titles, list) and titles and len(titles) <= 100, "SUPPLY_EXACT_COMMON_CLASS_TITLES")
        by_symbol[symbol] = dict(row, issuer_cik=None, error=None)
        title_map[symbol] = {title(t) for t in titles}
        if row.get("issuer_cik") is not None:
            issued = date.fromisoformat(day(row["identity_on"]))
            age = (cutoff.astimezone(ET).date()-issued).days
            if 1 <= age <= PROFILE["maximum_identity_age_days"]:
                by_symbol[symbol]["issuer_cik"] = cik(row["issuer_cik"])
            else:
                by_symbol[symbol]["error"] = "stale_or_unavailable_identity"
    missing = [r for r in by_symbol.values() if r["issuer_cik"] is None and not r["error"]]
    if missing:
        raw = sources.get(TICKERS, DIRECTORY_URL)
        obs = sources.records[TICKERS]["observed_at"]
        witness = request.get("identity_snapshot")
        if raw is not None and witness is not None:
            require(sha(raw) == witness["sha256"], "IDENTITY_SNAPSHOT_DIGEST_MISMATCH")
            obs = witness["observed_at"]
        matches = defaultdict(set)
        if raw is not None and obs and timedelta(0) <= cutoff-instant(obs) <= timedelta(days=365):
            rows, _, issues = parse_identities({"raw_complete":True}, raw.decode("utf-8-sig"))
            if not issues:
                for identity in rows:
                    matches[identity["ticker"]].add(cik(identity["payload"]["cik"]))
        for member in missing:
            owners = matches[member["symbol"]]
            if len(owners) == 1:
                member["issuer_cik"] = next(iter(owners))
            else:
                member["error"] = "issuer_identity_unresolved"
    excluded = defaultdict(set)
    for s, m in by_symbol.items():
        labels = m.get("excluded_security_titles", [])
        require(isinstance(labels,list) and len(labels) <= 100, "INVALID_EXCLUDED_CLASS_TITLES")
        excluded[m["issuer_cik"]].update(title(t) for t in labels)
    for s, m in by_symbol.items():
        require(not title_map[s].intersection(excluded[m["issuer_cik"]]), "CONFLICTING_CLASS_TITLES")
    return by_symbol, title_map, excluded


def submissions(data):
    require(isinstance(data, dict) and all(isinstance(v,list) for v in data.values()) and
            {"form","filingDate","accessionNumber","primaryDocument"} <= data.keys(), "MALFORMED_SUBMISSIONS_COLUMNS")
    size = len(data["form"])
    require(size <= 200000 and all(len(v)==size for v in data.values()), "INCOMPLETE_SUBMISSIONS_COLUMNS")
    for i, form in enumerate(data["form"]):
        require(isinstance(form,str) and form.strip(), "MISSING_SUBMISSION_FORM")
        if form in ("4", "4/A"):
            acc = data["accessionNumber"][i]
            require(isinstance(acc,str) and ACCESSION.fullmatch(acc), "INVALID_ACCESSION")
            yield {"accession":acc, "form":form, "filed_on":day(data["filingDate"][i]),
                   "accepted_at":data["acceptanceDateTime"][i] if "acceptanceDateTime" in data else None,
                   "primary":data["primaryDocument"][i]}


def inventory(issuer, sources, first, end, witness, snapshots):
    name = "CIK" + issuer.zfill(10)
    base = "https://data.sec.gov/submissions/"
    pages, issues, filings = [], [], {}
    def take(file):
        data = sources.get(file, base + file)
        pages.append(file)
        parsed = strict_load(data) if data is not None else None
        if data is None:
            issues.append("inventory_page_missing:" + file)
        if witness is not None and data is not None:
            w = witness["inventories"].get(file)
            if not w or w["sha256"] != sha(data) or instant(w["observed_at"]) > witness["cutoff"] or \
                    local_date(w["covered_through"]) < end or instant(w["covered_through"]) > instant(w["observed_at"]):
                issues.append("inventory_window_unwitnessed:" + file)
            elif w:
                columns = parsed.get("filings",{}).get("recent",parsed)
                dates = columns.get("filingDate",[])
                if any(date.fromisoformat(day(d)) > local_date(w["observed_at"]) for d in dates):
                    issues.append("inventory_contains_future_rows:" + file)
                if any(a and instant(a) > instant(w["observed_at"]) for a in columns.get("acceptanceDateTime",[])):
                    issues.append("inventory_contains_future_acceptance:" + file)
        return parsed
    def add(page):
        for r in submissions(page):
            filed = date.fromisoformat(r["filed_on"])
            if first <= filed < end:
                key = r["accession"]
                require(key not in filings or filings[key] == r, "CONFLICTING_ACCESSION_METADATA")
                filings[key] = r
    try:
        main = take(name+".json")
        if main is not None:
            require(cik(main["cik"]) == issuer, "SUBMISSIONS_ISSUER_MISMATCH")
            recent = main["filings"]["recent"]
            add(recent)
            if witness is None:
                observed = sources.records[name+".json"]["observed_at"]
                supplied = snapshots.get(name+".json")
                if supplied is not None:
                    require(supplied["sha256"] == sources.records[name+".json"]["sha256"],
                            "INVENTORY_DIGEST_MISMATCH")
                    observed = supplied["observed_at"]
                if not ((observed and local_date(observed) >= end) or
                        any(date.fromisoformat(day(d)) >= end for d in recent["filingDate"])):
                    issues.append("inventory_vintage_does_not_reach_cutoff")
            history = main["filings"]["files"]
            require(isinstance(history,list), "SUBMISSIONS_HISTORY_REQUIRED")
            for item in history:
                filename = item["name"]
                require(isinstance(filename,str) and re.fullmatch(name+r"-submissions-\d{3}\.json",filename),
                        "INVALID_HISTORICAL_PAGE_NAME")
                left,right = [date.fromisoformat(day(item[k])) for k in ("filingFrom","filingTo")]
                require(left <= right, "INVALID_HISTORY_RANGE")
                if right >= first and left < end:
                    page = take(filename)
                    if page is not None:
                        add(page)
    except (ValueError, KeyError, TypeError) as exc:
        if "DIGEST_MISMATCH" in str(exc) or "SOURCE_RECEIPT" in str(exc):
            raise
        issues.append("invalid_inventory:" + str(exc))
    return sorted(filings.values(), key=lambda r:r["accession"]), pages, issues


def xml_url(issuer, filing):
    primary = filing["primary"]
    require(type(primary) is str and re.fullmatch(r"(?:xslF345X\d{2}/)?[\w.-]+\.xml",primary,re.ASCII|re.I)
            and ".." not in primary, "RAW_PRIMARY_XML_UNRESOLVED")
    return f"https://www.sec.gov/Archives/edgar/data/{issuer}/{filing['accession'].replace('-','')}/{primary.split('/')[-1]}"


def owner_role(node):
    rel = node.find("reportingOwnerRelationship")
    if rel is None:
        return None
    flags = {child.tag:(child.text or "").strip().lower() for child in rel}
    def flag(key):
        val = flags.get(key)
        require(val in (None, "", "true","false","1","0"), "MALFORMED_OWNER_ROLE")
        return val in ("true","1")
    if flag("isDirector") or flag("isOfficer"):
        return True
    if flag("isTenPercentOwner") or flag("isOther") or {"isDirector","isOfficer"} <= flags.keys():
        return False
    return None


def filing_rows(raw, issuer, record, names, titles, excluded, cutoff):
    doc = raw.decode("utf-8-sig")
    root = _xml(doc)
    require(root.tag == "ownershipDocument" and root.findtext("documentType") == record["form"],
            "OWNERSHIP_DOCUMENT_IDENTITY_MISMATCH")
    if cik(root.findtext("issuer/issuerCik")) != issuer:
        return [], {}, {"rows":[],"scope":"other_reported_issuer","reporting_owner_ciks":[]}
    parsed = parse_market({"schema_version":1, "as_of":cutoff.isoformat(), "adapter":"sec_form4_xml",
        "id_prefix":record["accession"], "text":doc,
        "source":{"id":record["accession"],"url":record["url"]}, "available_at":cutoff.isoformat()})
    owners = {}
    for owner in root.findall("reportingOwner"):
        key = cik(owner.findtext("reportingOwnerId/rptOwnerCik"))
        role = owner_role(owner)
        require(key not in owners or owners[key] == role, "CONFLICTING_OWNER_ROLE")
        owners[key] = role
    targets, issues, details = [], defaultdict(set), []
    for i, row in enumerate(parsed["records"]):
        r = row["payload"]
        code = r["transaction_code"]
        candidate = r["transaction_type"] == PROFILE["table"] and code in PROFILE["directions"]
        detail = {"row":i,"table":r["transaction_type"],"code":code,"transaction_date":r["transaction_date"],
                  "class_title":r["security_title"],"ownership":r["direct_indirect"],"symbol":None,
                  "disposition":"outside_rule"}
        details.append(detail)
        if r["transaction_type"] == PROFILE["table"] and not code:
            for symbol in names: issues[symbol].add("unknown_transaction_code")
        if not candidate or r["direct_indirect"] == "I" or (owners and all(v is False for v in owners.values())):
            continue
        if r["security_title"] and title(r["security_title"]) in excluded:
            detail["disposition"] = "declared_other_class"
            continue
        matched = [s for s in names if r["security_title"] and title(r["security_title"]) in titles[s]]
        problem = None
        if len(matched) != 1: problem = "unmapped_or_ambiguous_common_class"
        elif r["direct_indirect"] != PROFILE["ownership"]: problem = "unknown_direct_ownership"
        elif not owners or len(owners) != 1 or None in owners.values(): problem = "unresolved_owner_attribution"
        elif r["acquired_disposed_code"] != PROFILE["directions"][code]: problem = "conflicting_transaction_direction"
        else:
            node = _xml(r["raw_xml"])
            try:
                quantity = Fraction(node.findtext("transactionAmounts/transactionShares/value") or "")
                require(quantity > 0 and day(r["transaction_date"]) <= record["filed_on"], "INVALID_TRANSACTION")
            except (ValueError, ZeroDivisionError, TypeError):
                problem = "invalid_transaction_shares_or_date"
        if problem:
            for symbol in matched or names: issues[symbol].add(problem)
            detail["disposition"] = problem
        else:
            symbol = matched[0]
            detail.update(symbol=symbol,disposition="included",owner_cik=next(iter(owners)),
                          shares=str(quantity),direction=PROFILE["directions"][code])
            targets.append((symbol,next(iter(owners)),quantity if code=="P" else -quantity))
    return targets, issues, {"rows":details,"reporting_owner_ciks":sorted(owners),
                            "original_filed_on":root.findtext("dateOfOriginalSubmission"),
                            "plan_flag_as_filed":root.findtext("aff10b5One"),"footnotes":parsed["adapter_metadata"]["footnotes"]}


def correction(amendment, originals, applied, links):
    """Only single, uniquely identifiable quantity corrections with explicit evidence are supported."""
    selected = [l for l in links if l["amendment_accession"] == amendment["accession"]]
    require(len(selected)==1, "UNRESOLVED_AMENDMENT")
    link = selected[0]
    original = originals.get(link["original_accession"])
    require(original and original["filed_on"] < amendment["filed_on"] and
            amendment["original_filed_on"] == original["filed_on"] and
            original["sha256"] == link["original_sha256"] and amendment["sha256"] == link["amendment_sha256"],
            "UNRESOLVED_AMENDMENT")
    idx = link["original_row"]
    require(type(idx) is int and 0 <= idx < len(original["rows"]) and
            type(link["amendment_row"]) is int and link["amendment_row"] == 0 and len(amendment["rows"])==1,
            "UNRESOLVED_AMENDMENT")
    before, after = original["rows"][idx], amendment["rows"][0]
    key = ("symbol","transaction_date","owner_cik","code","direction","table","ownership")
    require(before["disposition"] == after["disposition"] == "included" and
            all(after.get(k)==before.get(k) for k in key) and
            sum(all(r.get(k)==before.get(k) for k in key) for r in original["rows"]) == 1 and
            (original["accession"],idx) not in applied, "UNRESOLVED_AMENDMENT")
    applied.add((original["accession"],idx))
    direction = 1 if after["code"] == "P" else -1
    amendment["corrected_accession"] = original["accession"]
    amendment["corrected_row"] = idx
    return [(after["symbol"], after["owner_cik"], direction*(Fraction(after["shares"])-Fraction(before["shares"])))]


def evaluate(request, sources, witnesses=None):
    require(isinstance(request,dict) and {"universe_id","as_of","timing_basis","members"} <= request.keys()
            and not set(request)-{"universe_id","as_of","timing_basis","members","identity_snapshot","inventory_snapshots","amendment_links"}, "INVALID_REQUEST_FIELDS")
    text(request["universe_id"],"UNIVERSE_ID_REQUIRED")
    cutoff = instant(request["as_of"])
    end = cutoff.astimezone(ET).date()
    first = end-timedelta(days=PROFILE["window_days"])
    mode = request["timing_basis"]
    require(mode in ("reported_filing_day","witnessed"), "UNKNOWN_TIMING_BASIS")
    witness = None
    if mode == "witnessed":
        witness = witnesses or {"inventories":{},"filings":{}}
        require(isinstance(witness,dict) and set(witness)=={"inventories","filings"}
                and all(isinstance(v,dict) for v in witness.values()), "INVALID_VISIBILITY_WITNESSES")
        witness = dict(witness,cutoff=cutoff)
    elif witnesses is not None:
        raise ValueError("WITNESSES_REQUIRE_WITNESSED_TIMING")
    members, titles, excluded = resolve_members(request,sources,cutoff)
    by_issuer = defaultdict(list)
    reasons = defaultdict(set)
    totals = defaultdict(lambda: defaultdict(Fraction))
    included = defaultdict(int)
    counts = defaultdict(int)
    ledgers = []
    for symbol, member in members.items():
        if member["error"]:
            reasons[symbol].add(member["error"])
        else:
            by_issuer[member["issuer_cik"]].append(symbol)
    for issuer, names in sorted(by_issuer.items()):
        filings,pages,issues = inventory(issuer,sources,first,end,witness, request.get("inventory_snapshots",{}))
        for symbol in names:
            reasons[symbol].update(issues)
            counts[symbol] = len(filings)
        ledger = {"issuer_cik":issuer,"pages":pages,"inventory_issues":issues,"filings":[]}
        ledgers.append(ledger)
        originals, amended = {}, set()
        ordered = sorted(filings, key=lambda f:(f["form"] == "4/A", f["filed_on"], f["accession"]))
        for f in ordered:
            rec = dict(f, disposition="evaluated")
            ledger["filings"].append(rec)
            try:
                if f["accepted_at"]:
                    require(instant(f["accepted_at"]) <= cutoff, "ACCEPTANCE_AFTER_CUTOFF")
                url = xml_url(issuer,f)
                raw = sources.get(f["accession"]+".xml",url)
                require(raw is not None, "MISSING_PRIMARY_XML")
                rec.update(url=url,sha256=sha(raw))
                if witness is not None:
                    w = witness["filings"].get(f["accession"])
                    require(w and w["sha256"]==sha(raw) and instant(w["observed_at"]) <= cutoff
                            and (not f["accepted_at"] or instant(w["observed_at"])>=instant(f["accepted_at"])),
                            "UNWITNESSED_FILING_OR_CLOCK_CONFLICT")
                    rec["witnessed_at"] = w["observed_at"]
                targets, gaps, info = filing_rows(raw,issuer,rec,names,titles,excluded[issuer],cutoff)
                rec.update(info)
                if info.get("scope") == "other_reported_issuer":
                    continue
                if f["form"] == "4/A":
                    targets = correction(rec, originals, amended, request.get("amendment_links",[]))
                    rec["disposition"] = "matched_quantity_correction"
                else:
                    originals[rec["accession"]] = rec
                for symbol, vals in gaps.items(): reasons[symbol].update(vals)
                for sym,owner,qty in targets:
                    totals[sym][owner] += qty
                    included[sym] += int(f["form"] != "4/A")
            except (KeyError,TypeError,ValueError) as exc:
                if "DIGEST_MISMATCH" in str(exc) or "SOURCE_RECEIPT" in str(exc):
                    raise
                rec["disposition"] = str(exc)
                for symbol in names: reasons[symbol].add(str(exc))
    coverage = []
    for symbol in sorted(members):
        amounts = totals[symbol]
        buyers = sum(v > 0 for v in amounts.values())
        sellers = sum(v < 0 for v in amounts.values())
        state = ("partial" if reasons[symbol] else "no_filings" if not counts[symbol] else
                 "no_qualifying_transactions" if not included[symbol] else "scored")
        coverage.append({"symbol":symbol,"issuer_cik":members[symbol]["issuer_cik"],"status":state,
                         "issues":sorted(reasons[symbol]),"filings":counts[symbol],"included_rows":included[symbol],
                         "observed_net_buyers":buyers,"observed_net_sellers":sellers,
                         "score":None if reasons[symbol] else buyers-sellers})
    ranked = sorted(({"symbol":r["symbol"],"score":r["score"]} for r in coverage if r["score"] is not None),
                    key=lambda r:(-r["score"],r["symbol"]))
    return {"strategy_id":PROFILE["strategy_id"],"strategy_version":PROFILE["version"],
            "universe_id":request["universe_id"],"as_of":request["as_of"],"timing_basis":mode,
            "filing_window":{"first_inclusive":first.isoformat(),"end_exclusive":end.isoformat()},
            "coverage":coverage,"rankings":ranked,"ledgers":ledgers,
            "counts":{"expected":len(members),"ranked":len(ranked),"unknown":len(members)-len(ranked)},
            "scope":"Within the supplied issuer submissions inventory. Date-based reconstruction lacks verified historical dissemination; witnessed mode uses supplied public-observation evidence."}


def run(mode, request_file, directory, *, source_dir=None, witness_file=None, max_requests=10000):
    directory = no_redirects(Path(directory))
    require(not directory.resolve().is_relative_to(ROOT),"PRIVATE_OUTPUT_OUTSIDE_SKILL_REQUIRED")
    if mode == "replay":
        manifest = read_json(safe_path(directory,"manifest.json"))
        require(manifest["schema_version"]==1,"UNKNOWN_BUNDLE_FORMAT")
        req_raw = bounded_read(safe_path(directory,"request.json"),LIMIT)
        require(sha(req_raw)==manifest["request_sha256"],"REQUEST_DIGEST_MISMATCH")
        obs = None
        if manifest["witness_sha256"] is not None:
            raw = bounded_read(safe_path(directory,"witnesses.json"),LIMIT)
            require(sha(raw)==manifest["witness_sha256"],"WITNESS_DIGEST_MISMATCH")
            obs = strict_load(raw)
        sources = Sources(directory,replay=manifest["sources"])
        out = evaluate(strict_load(req_raw),sources,obs)
        require(set(sources.records)==set(manifest["sources"]),"UNEXPECTED_SOURCE_RECEIPT")
        require(sha(json_bytes(out))==manifest["result_sha256"] and
                bounded_read(safe_path(directory,"result.json"),128*1024*1024)==json_bytes(out),"RESULT_REPLAY_MISMATCH")
        return out
    if mode == "capture":
        require(os.environ.get("AI_TRADING_NETWORK_MODE","online")=="online" and
                os.environ.get("AI_TRADING_SEC_USER_AGENT"),"OPT_IN_SEC_CONTACT_REQUIRED")
    require(1 <= max_requests <= 100000, "INVALID_REQUEST_BUDGET")
    raw = bounded_read(request_file,LIMIT)
    req = strict_load(raw)
    obs_raw = bounded_read(witness_file,LIMIT) if witness_file else None
    directory.mkdir(exist_ok=False)
    (directory/"raw").mkdir()
    (directory/"transport").mkdir()
    (directory/"request.json").write_bytes(raw)
    if obs_raw is not None: (directory/"witnesses.json").write_bytes(obs_raw)
    sources = Sources(directory,source_dir=source_dir,max_requests=max_requests)
    out = evaluate(req,sources,strict_load(obs_raw) if obs_raw is not None else None)
    data = json_bytes(out)
    require(len(data) <= 128*1024*1024, "OUTPUT_LIMIT_PARTITION_UNIVERSE")
    (directory/"result.json").write_bytes(data)
    (directory/"manifest.json").write_bytes(json_bytes({"schema_version":1,"request_sha256":sha(raw),
        "sources":sources.records,"witness_sha256":sha(obs_raw) if obs_raw is not None else None,
        "result_sha256":sha(data)}))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command",required=True)
    quarter = commands.add_parser("check-quarters")
    quarter.add_argument("directory",type=Path)
    quarter.add_argument("archives",type=Path,nargs="+")
    for command in ("capture","import","replay"):
        p = commands.add_parser(command)
        if command != "replay": p.add_argument("request",type=Path)
        if command == "import": p.add_argument("source_dir",type=Path)
        p.add_argument("directory",type=Path)
        if command != "replay": p.add_argument("--witnesses",type=Path)
        if command == "capture": p.add_argument("--max-requests",type=int,default=10000)
    a = parser.parse_args()
    try:
        if a.command == "check-quarters":
            from form4_quarters import check_quarters
            result = check_quarters(run("replay",None,a.directory),a.archives)
        else:
            result = run(a.command,getattr(a,"request",None),a.directory,source_dir=getattr(a,"source_dir",None),
                         witness_file=getattr(a,"witnesses",None),max_requests=getattr(a,"max_requests",10000))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.exit(2,f"{exc}\n")
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
