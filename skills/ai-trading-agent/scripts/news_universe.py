"""Replay dated issuer news rankings from local, hash-bound source captures."""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import xml.etree.ElementTree as ET

from evidence_storage import bounded_read, safe_path
import filing_documents
import news_sources
from point_in_time_data import strict_load, timestamp
from quant_data_contracts import day, instant, require, text, digest
import sentiment_toolkit

TIERS = {"news-headline-sentiment": "headline", "news-excerpt-sentiment": "excerpt",
         "news-fulltext-sentiment": "fulltext"}
ADAPTERS = set(news_sources.PARSERS) | {"sec_document", "licensed_text"}
FAILURES = {"unavailable", "denied", "rate_limited", "not_checked", "parse_failed", "rights_withheld"}
VERS = "1.0.0"
FEED_PRESETS = Path(__file__).resolve().parents[1]/"profiles/financial-news-feeds-v1.json"


def keys(row, required, optional=()):
    require(isinstance(row, dict) and set(required) <= row.keys() <= set(required) | set(optional),
            "INCORRECT_FIELDS: " + ", ".join(required))


def strings(values, name):
    require(isinstance(values, list), name)
    for value in values:
        text(value, name)
    require(len(values) == len(set(values)), "DUPLICATE_" + name)
    return values


def validate(plan):
    keys(plan, ("strategy_id", "cutoffs", "members", "sources"), ("captures", "event_groups"))
    require(plan["strategy_id"] in TIERS, "UNKNOWN_STRATEGY")
    cutoffs = [timestamp(x) for x in strings(plan["cutoffs"], "CUTOFF")]
    require(len(set(map(instant, cutoffs))) == len(cutoffs), "DUPLICATE_INSTANT")
    epochs = defaultdict(list)
    require(isinstance(plan["members"], list) and plan["members"], "MEMBERS_REQUIRED")
    for m in plan["members"]:
        keys(m, ("id", "from", "through", "known_at", "aliases"))
        name, start, end = text(m["id"], "MEMBER_ID"), day(m["from"]), m["through"]
        require(end is None or day(end) >= start, "MEMBER_INTERVAL")
        require(strings(m["aliases"], "ALIAS"), "ALIASES_REQUIRED")
        instant(m["known_at"])
        epochs[name].append(m)
    for rows in epochs.values():
        rows.sort(key=lambda m: m["from"])
        for before, after in zip(rows, rows[1:]):
            require(before["through"] is not None and before["through"] < after["from"], "OVERLAPPING_MEMBERSHIP")
    sources = {}
    require(isinstance(plan["sources"], list) and plan["sources"], "SOURCES_REQUIRED")
    for src in plan["sources"]:
        keys(src, ("id", "adapter", "url", "source_kind", "scope", "permitted_tiers", "retention_basis"),
             ("cik", "published_at", "form_type", "poll_seconds", "result_cap", "full_feed_bodies"))
        sid, adapter = src["id"], src["adapter"]
        require(isinstance(sid, str) and re.fullmatch(r"[a-z0-9_-]{1,80}", sid) and sid not in sources,
                "UNIQUE_SOURCE_ID_REQUIRED")
        require(adapter in ADAPTERS and src["source_kind"] in news_sources.SOURCE_KINDS, "SOURCE_TYPE")
        url = urlsplit(text(src["url"], "SOURCE_URL"))
        require(url.scheme == "https" and url.hostname and not url.username and not url.password, "SOURCE_HTTPS_URL")
        require(isinstance(src["scope"], list) and
                set(strings(src["scope"], "SCOPE")) <= epochs.keys() and src["scope"], "KNOWN_SOURCE_SCOPE_REQUIRED")
        require(set(strings(src["permitted_tiers"], "PERMITTED_TIERS")) <= set(TIERS.values()), "UNKNOWN_TIER")
        if src["permitted_tiers"]:
            text(src["retention_basis"], "LOCAL_RETENTION_BASIS_REQUIRED")
        if "full_feed_bodies" in src:
            require(adapter == "rss" and type(src["full_feed_bodies"]) is bool, "RSS_BODY_DECLARATION")
        if adapter == "sec_document":
            filing_documents.validate_sec_url(src["url"])
            filing_documents.form_name(src.get("form_type", "8-K"))
        if adapter in ("sec_document", "licensed_text") and src.get("published_at") is not None:
            instant(src["published_at"])
        if adapter == "sec_submissions":
            cik = str(src.get("cik", ""))
            require(re.fullmatch(r"[0-9]{1,10}", cik) and
                    src["url"] == f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", "SEC_SUBMISSIONS_URL_CIK")
        if adapter == "gdelt":
            declared = src.get("result_cap")
            query = parse_qs(url.query.lower()).get("maxrecords", ["75"])
            require(len(query) == 1 and query[0].isdigit() and 1 <= int(query[0]) <= 250, "GDELT_LIMIT")
            if declared is not None:
                require(type(declared) is int and 1 <= declared <= int(query[0]), "SOURCE_RESULT_CAP")
        elif "result_cap" in src:
            require(type(src["result_cap"]) is int and src["result_cap"] > 0, "SOURCE_RESULT_CAP")
        sources[sid] = src
    groups = plan.get("event_groups", [])
    require(isinstance(groups, list), "EVENT_GROUP_LIST")
    mapped = set()
    for group in groups:
        keys(group, ("id", "urls", "known_at"))
        text(group["id"], "EVENT_GROUP_ID")
        instant(group["known_at"])
        urls = strings(group["urls"], "GROUP_URL")
        require(urls and not mapped.intersection(urls), "AMBIGUOUS_EVENT_GROUP")
        mapped.update(urls)
    return sorted(cutoffs, key=instant), epochs, sources


def visible(epochs, date, as_of):
    return {name: m["aliases"] for name, rows in epochs.items() for m in rows
            if m["from"] <= date and (m["through"] is None or date <= m["through"])
            and instant(m["known_at"]) <= as_of}


def source_rows(src, raw, observed):
    adapter = src["adapter"]
    if adapter in news_sources.PARSERS:
        rows = news_sources.PARSERS[adapter](raw, src)
        if adapter == "rss" and src.get("full_feed_bodies"):
            # parse_feed has already validated this exact UTF-8 document and rejected DTD/entity declarations.
            element = ET.fromstring(raw)
            items = [item for item in element.iter() if news_sources.local(item.tag) in ("item", "entry")]
            for row, node in zip(rows, items):
                body = next((child for child in node if child.tag in {
                    "{http://purl.org/rss/1.0/modules/content/}encoded", "{http://www.w3.org/2005/Atom}content"}
                    and not child.get("src") and child.get("type", "text") in ("text","html","xhtml","text/html")), None)
                if body is not None:
                    row["fulltext"] = news_sources.plain(" ".join(body.itertext()))
        return rows
    if adapter == "licensed_text":
        content = raw.decode("utf-8-sig")
    else:
        doc = filing_documents.extract_document(raw, source_id=src["id"], form_type=src.get("form_type", "8-K"),
                                               source_url=src["url"], retrieved_at=observed)
        content = doc["normalized_text"]
    return [{"url": src["url"], "fulltext": content, "published_at": src.get("published_at")}]


def load_captures(plan, sources, root):
    require(isinstance(plan.get("captures"), list), "CAPTURES_REQUIRED")
    out = defaultdict(list)
    seen = set()
    tier = TIERS[plan["strategy_id"]]
    for cap in plan["captures"]:
        keys(cap, ("source_id", "observed_at", "status"), ("path", "sha256"))
        sid, when = cap["source_id"], instant(cap["observed_at"])
        require(sid in sources and (sid, when) not in seen, "UNKNOWN_OR_DUPLICATE_CAPTURE")
        seen.add((sid, when))
        src = sources[sid]
        status, rows = cap["status"], []
        tag = cap.get("sha256")
        if status == "ok":
            require({"path", "sha256"} <= cap.keys(), "RAW_SOURCE_REQUIRED")
            require(tier in src["permitted_tiers"] and src["retention_basis"], "UNPERMITTED_CAPTURE")
            raw = bounded_read(safe_path(root, cap["path"]), filing_documents.MAX_BYTES)
            require(hashlib.sha256(raw).hexdigest() == tag, "SOURCE_DIGEST_MISMATCH")
            try:
                rows = source_rows(src, raw, cap["observed_at"])
                limit = src.get("result_cap")
                if src["adapter"] == "gdelt" and limit is None:
                    limit = int(parse_qs(urlsplit(src["url"]).query.lower()).get("maxrecords", ["75"])[0])
                if limit is not None and len(rows) >= limit:
                    status = "capped"
            except (ValueError, ET.ParseError, KeyError, TypeError, AttributeError, IndexError):
                status = "parse_failed"
        else:
            require(status in FAILURES and tag is None and "path" not in cap, "INVALID_FAILURE_RECEIPT")
        out[sid].append((when, status, tag, rows))
    for rows in out.values():
        rows.sort(key=lambda row: row[0])
    return out


def item_versions(src, samples, cutoff):
    """Keep the latest observed revision for each source item, preserving its first known clock."""
    versions = {}
    ambiguous = set()
    for when, status, tag, rows in samples:
        if when > cutoff:
            break
        by_key = defaultdict(dict)
        for row in rows:
            identity = row.get("source_item_id") or row.get("url") or digest(row)
            by_key[identity][digest(row)] = row
        for identity, variants in by_key.items():
            previous = versions.get(identity)
            signature = min(variants)
            if len(variants) > 1:
                ambiguous.add(identity)
            else:
                ambiguous.discard(identity)
            if previous is None or previous[0] != signature or previous[4]:
                versions[identity] = (signature, when, tag, variants[signature], len(variants) > 1)
    return [(data[:4], identity in ambiguous) for identity, data in versions.items()]


def event_weights(observations):
    """Connect duplicate text, shared article links and explicitly reviewed syndication for one issuer."""
    parents = {}
    def root(key):
        parents.setdefault(key, key)
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key
    for obs in observations:
        keys = obs["event_keys"]
        for key in keys[1:]:
            a, b = root(keys[0]), root(key)
            parents[max(a,b)] = min(a,b)
    groups = defaultdict(dict)
    for obs in observations:
        fingerprint = obs["event_keys"][0]
        group = root(fingerprint)
        groups[group][fingerprint] = (obs["polarity"], obs.pop("weight"))
        obs.pop("event_keys")
        obs["event"] = group
    weighted = []
    for distinct in groups.values():
        total = sum(w for _, w in distinct.values())
        weighted.append((sum(v*w for v,w in distinct.values())/total, max(w for _,w in distinct.values())))
    return weighted


def score_cutoff(plan, epochs, sources, captures, stamp):
    cutoff = instant(stamp)
    start = cutoff - timedelta(days=7)
    tier = TIERS[plan["strategy_id"]]
    members = visible(epochs, cutoff.date().isoformat(), cutoff)
    notes = {sym: Counter() for sym in members}
    signals = defaultdict(list)
    source_log, events = [], []
    dated_matchers = {}
    unknown = [name for name, rows in epochs.items() if name not in members and any(
        m["from"] <= cutoff.date().isoformat() and (m["through"] is None or cutoff.date().isoformat() <= m["through"]) for m in rows)]
    groups = {url: g["id"] for g in plan.get("event_groups", []) if instant(g["known_at"]) <= cutoff for url in g["urls"]}
    for sid, src in sorted(sources.items()):
        scope = set(src["scope"]) & members.keys()
        samples = [cap for cap in captures.get(sid, []) if cap[0] <= cutoff]
        state = samples[-1][1] if samples else "unobserved"
        if tier not in src["permitted_tiers"]:
            state = "rights_withheld"
        latest = samples[-1][0].isoformat() if samples else None
        source_log.append({"source_id": sid, "latest_status": state, "latest_observed_at": latest,
                           "capture_count": len(samples), "scope_count": len(scope)})
        seen = set()
        for (signature, when, raw_hash, row), conflict in item_versions(src, samples, cutoff):
            field = {"headline":"title", "excerpt":"summary", "fulltext":"fulltext"}[tier]
            value = row.get(field, "")
            hint = value or row.get("title", "")
            pub_label = row.get("published_at")
            try:
                pub = news_sources.stamp(pub_label) if pub_label else None
                updated = news_sources.stamp(row["updated_at"]) if row.get("updated_at") else None
            except (ValueError, TypeError, OverflowError):
                pub, updated = None, None
            if pub and pub < start:
                continue
            date = (pub or when).date().isoformat()
            if date not in dated_matchers:
                aliases = visible(epochs, date, cutoff)
                patterns = {name: re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, terms)) + r")(?!\w)", re.I)
                            for name, terms in aliases.items()}
                dated_matchers[date] = (aliases, patterns)
            aliases, patterns = dated_matchers[date]
            found = {name for name, pattern in patterns.items() if pattern.search(hint)}
            candidates = found & scope
            if not candidates and scope and (not hint or len(src["scope"]) == 1):
                candidates = set(scope) if not hint or len(scope) == 1 else set()
            seen.update(candidates)
            reason = None
            if conflict:
                reason = "ambiguous_revision"
            elif not pub or pub > when or (updated and updated > when):
                reason = "publication_clock_unresolved"
            elif row.get("evidence_kind") in {"FILING_METADATA_ONLY", "EXCHANGE_STATUS_EVENT"} or not value.strip():
                reason = "tier_text_unavailable"
            if reason:
                for sym in candidates:
                    notes[sym][reason] += 1
                continue
            # Match against the full dated alias population, including names outside this source's scope.
            if len(found) != 1:
                for sym in candidates:
                    notes[sym]["ambiguous_entity" if found else "unmapped_text"] += 1
                continue
            sym = next(iter(found))
            if sym not in scope:
                continue
            rec = {"id": signature, "source": sid, "published_at": pub.isoformat(), "available_at": when.isoformat(),
                   "text": value}
            report = sentiment_toolkit.analyze({"as_of": stamp, "window_start": start.isoformat(),
                "entities": {sym: aliases[sym]}, "records": [rec], "required_aspects": ["overall"]})
            scored = [r["polarity"] for r in report["scores"] if r["polarity"] is not None]
            if not scored:
                notes[sym]["no_lexical_score"] += 1
                continue
            fingerprint = digest([" ".join(value.casefold().split()), pub.isoformat()])
            url = row.get("url")
            event_keys = ["text:" + fingerprint]
            if url and url != src["url"] and urlsplit(url).scheme in ("http", "https"):
                event_keys.append("url:" + url.split("#", 1)[0])
            if url in groups:
                event_keys.append("reviewed:" + groups[url])
            obs = {"id": signature, "source_id": sid, "issuer": sym, "event_keys": event_keys, "url": url,
                   "published_at": pub.isoformat(), "available_at": when.isoformat(), "source_sha256": raw_hash,
                   "text_sha256": hashlib.sha256(value.encode()).hexdigest(), "polarity": sum(scored)/len(scored),
                   "weight": 2 ** (-(cutoff-pub).total_seconds()/(72*3600))}
            signals[sym].append(obs)
            events.append(obs)
        for sym in scope:
            if state not in {"ok", "capped"}:
                notes[sym][state] += 1
            if state == "capped" or any(cap[1] == "capped" and start <= cap[0] for cap in samples):
                notes[sym]["truncated_source"] += 1
            if latest and samples[-1][0].date() != cutoff.date():
                notes[sym]["no_capture_on_cutoff_date"] += 1
            if sym not in seen and state in {"ok", "capped"}:
                notes[sym]["no_matching_observed_item"] += 1
    rows = []
    for sym in sorted(members):
        weighted = event_weights(signals[sym])
        denom = sum(w for _, w in weighted)
        score = sum(v*w for v,w in weighted)/denom if weighted else None
        if not any(sym in src["scope"] for src in sources.values()):
            notes[sym]["no_configured_source"] += 1
        rows.append({"id": sym, "score": score, "distinct_events": len(weighted),
                     "coverage": dict(sorted(notes[sym].items()))})
    return {"cutoff": stamp, "unknown_membership_ids": sorted(unknown), "rankings": sorted((r for r in rows if r["score"] is not None),
                                               key=lambda r: (-r["score"], r["id"])),
            "members": rows, "sources": source_log, "scored_observations": events}


def replay(plan, root):
    cutoffs, epochs, sources = validate(plan)
    require(cutoffs, "CUTOFF_REQUIRED")
    captures = load_captures(plan, sources, root)
    return {"strategy_id": plan["strategy_id"], "strategy_version": VERS, "input_sha256": digest(plan),
            "coverage_scope": "configured sources and observed items only",
            "results": [score_cutoff(plan, epochs, sources, captures, t) for t in cutoffs]}


def prior_history(plan, request, destination):
    """Carry original observations forward only under the same source, rights and identity definitions."""
    old = strict_load(request.read_bytes())
    for key in ("strategy_id", "sources", "members", "event_groups"):
        require(old.get(key) == plan.get(key), "PRIOR_PLAN_SCOPE_CHANGED")
    _, _, sources = validate(old)
    load_captures(old, sources, request.parent)
    target = destination/"history"
    target.mkdir()
    history = []
    for cap in old["captures"]:
        item = dict(cap)
        if cap["status"] == "ok":
            data = bounded_read(safe_path(request.parent, cap["path"]), filing_documents.MAX_BYTES)
            actual = hashlib.sha256(data).hexdigest()
            require(actual == cap["sha256"], "SOURCE_DIGEST_MISMATCH")
            path = target/(actual + ".bin")
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(data)
            item["path"] = path.relative_to(destination).as_posix()
        history.append(item)
    return history


def collect(plan, destination, state=None, prior=None):
    """One caller-invoked capture; only declared, retainable raw sources enter the private packet."""
    cutoffs, _, sources = validate(plan)
    require("captures" not in plan, "COLLECT_PLAN_HAS_CAPTURES")
    require(os.environ.get("AI_TRADING_NETWORK_MODE", "online") == "online", "NETWORK_DISABLED")
    destination = Path(destination).resolve()
    require(not destination.is_relative_to(Path(__file__).resolve().parents[1]), "USE_PRIVATE_OUTPUT")
    if state is not None:
        require(not Path(state).resolve().is_relative_to(Path(__file__).resolve().parents[1]), "USE_PRIVATE_STATE")
    destination.mkdir(parents=True, exist_ok=False)
    tier, captures, feeds = TIERS[plan["strategy_id"]], [], []
    if prior is not None:
        captures.extend(prior_history(plan, Path(prior), destination))

    def receipt(sid, status, **fields):
        captures.append(dict(source_id=sid, observed_at=datetime.now(timezone.utc).isoformat(), status=status, **fields))
    for sid, src in sources.items():
        if tier not in src["permitted_tiers"]:
            receipt(sid, "rights_withheld")
        elif src["adapter"] in news_sources.PARSERS:
            feeds.append({k:v for k,v in src.items() if k in {"id","url","source_kind","adapter","poll_seconds","cik"}})
        elif src["adapter"] == "sec_document":
            try:
                doc = filing_documents.fetch_document(src["url"], destination/("doc-"+sid), source_id=sid,
                                                      form_type=src.get("form_type","8-K"))
                receipt(sid, "ok", path=f"doc-{sid}/original.bin", sha256=doc["raw_sha256"])
            except (ValueError, OSError):
                receipt(sid, "unavailable")
            time.sleep(1)
        else:
            receipt(sid, "not_checked")
    for is_sec in (False, True):
        batch = [f for f in feeds if (f["adapter"] == "sec_submissions") == is_sec]
        if not batch:
            continue
        folder = "sec-poll" if is_sec else "poll"
        ua = os.environ.get("AI_TRADING_SEC_USER_AGENT", "") if is_sec else "AI-Trading-Agent issuer news research/1.0"
        if is_sec and not re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", ua):
            for f in batch:
                receipt(f["id"], "not_checked")
            continue
        cache = destination/(folder+"-state.json")
        if state is not None:
            cache = Path(str(state)+".sec") if is_sec else Path(state)
        poll = news_sources.poll({"sources": batch, "user_agent": ua}, cache, destination/folder)
        for row in poll["sources"]:
            sid, status = row["source_id"], row["status"]
            capture = {"source_id":sid, "observed_at":row["checked_at"]}
            if status in {"PARSED", "EMPTY_VALID"}:
                capture.update(status="ok", path=f"{folder}/{sid}.response", sha256=row["response_sha256"])
            else:
                capture["status"] = {"ACCESS_DENIED":"denied", "RATE_LIMITED":"rate_limited",
                    "NOT_DUE":"not_checked", "UNCHANGED":"not_checked"}.get(status, "unavailable")
            captures.append(capture)
    request = dict(plan, captures=captures, cutoffs=cutoffs or [datetime.now(timezone.utc).isoformat()])
    news_sources.save_json(destination/"request.json", request)
    result = replay(request, destination)
    news_sources.save_json(destination/"result.json", result)
    return result


def publisher_plan(universe, publisher_ids):
    keys(universe, ("strategy_id", "cutoffs", "members", "retention_basis"), ("yahoo_symbols",))
    require(TIERS.get(universe["strategy_id"]) in {"headline","excerpt"}, "PUBLISHER_PRESETS_ARE_FEED_TIERS")
    basis = text(universe["retention_basis"], "LOCAL_FEED_RETENTION_BASIS")
    presets = strict_load(FEED_PRESETS.read_bytes())["presets"]
    by_id = {item["id"]: item for item in presets}
    ids = strings(publisher_ids, "PUBLISHER")
    require(ids and all(sid in by_id for sid in ids), "UNKNOWN_PUBLISHER")
    scope = sorted({m["id"] for m in universe["members"]})
    mappings = universe.get("yahoo_symbols", {})
    require(isinstance(mappings, dict) and set(mappings) <= set(scope), "UNKNOWN_YAHOO_MAPPING")
    sources = []
    for sid in ids:
        preset = by_id[sid]
        base = {"id": sid, "url": preset["url"], "source_kind": preset["source_kind"], "adapter":preset["adapter"],
                "permitted_tiers": [TIERS[universe["strategy_id"]]], "retention_basis":basis, "scope":scope}
        if sid != "yahoo-finance":
            sources.append(base)
            continue
        for pos in range(0, len(scope), 20):
            batch = scope[pos:pos+20]
            tickers = [mappings.get(i,i) for i in batch]
            require(all(isinstance(t,str) and re.fullmatch(r"[A-Za-z0-9.=-]{1,24}", t) for t in tickers),
                    "SUPPLY_YAHOO_TICKER_MAPPING")
            query = urlencode({"s":",".join(tickers), "region":"US", "lang":"en-US"})
            batch_id = sid if pos == 0 else f"{sid}-{pos//20 + 1}"
            sources.append(dict(base,id=batch_id,scope=batch,url=preset["url"]+"?"+query))
    plan = {k: v for k,v in universe.items() if k not in {"retention_basis","yahoo_symbols"}}
    plan["sources"] = sources
    validate(plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    route = actions.add_parser("publisher-plan")
    route.add_argument("universe", type=Path)
    route.add_argument("publishers", nargs="+")
    route = actions.add_parser("replay")
    route.add_argument("request", type=Path)
    route.add_argument("root", type=Path)
    route = actions.add_parser("collect")
    route.add_argument("plan", type=Path)
    route.add_argument("destination", type=Path)
    route.add_argument("--state", type=Path)
    route.add_argument("--prior", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "publisher-plan":
            result = publisher_plan(strict_load(args.universe.read_bytes()), args.publishers)
        elif args.action == "replay":
            result = replay(strict_load(args.request.read_bytes()), args.root)
        else:
            result = collect(strict_load(args.plan.read_bytes()), args.destination, args.state, args.prior)
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
