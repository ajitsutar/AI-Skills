"""Capture and replay a bounded private set of portfolio research sources."""
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import quote, urlencode, urlsplit
from xml.etree.ElementTree import ParseError

from evidence_storage import bounded_read, no_redirects, safe_path
from news_sources import fetch, iso, stamp
from point_in_time_data import strict_load
from portfolio_event_extract import event, reported_facts, release, rss, sec_submissions
from public_rating_table import parse_rows
from quant_data_contracts import require

CHANNELS = ("earnings", "guidance", "ratings", "material", "sentiment")
ADAPTERS = {
    "publisher_rss": CHANNELS, "publisher_sitemap": CHANNELS, "issuer_rss": ("earnings", "guidance", "material", "sentiment"),
    "ratings_table": ("ratings",), "issuer_release": ("earnings", "guidance"),
    "sec_submissions": ("earnings",), "sec_facts": ("earnings",),
}
SINGLE = {"issuer_rss", "issuer_release", "ratings_table", "sec_submissions", "sec_facts"}
LIMIT = 32_000_000


def now():
    return iso(datetime.now(timezone.utc))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def source(id_, adapter, url, symbols):
    return {"id": id_, "adapter": adapter, "url": url, "symbols": symbols}


def presets(holdings, publishers=None):
    sources = []
    for h in holdings:
        s = h["symbol"]
        sources.append(source("ratings-"+s, "ratings_table", "https://finviz.com/stock?t="+quote(s), [s]))
        if h.get("issuer_cik"):
            cik = str(int(h["issuer_cik"])).zfill(10)
            for kind, sub in (("sec_submissions","submissions"), ("sec_facts","api/xbrl/companyfacts")):
                sources.append(source(kind+"-"+s, kind, f"https://data.sec.gov/{sub}/CIK{cik}.json", [s]))
    profile=Path(__file__).resolve().parents[1]/"profiles/financial-news-feeds-v1.json"
    entries={r["id"]:r for r in strict_load(profile.read_bytes())["presets"]}
    ids=list(entries) if publishers is None else publishers
    require(isinstance(ids,list) and len(set(ids))==len(ids) and set(ids)<=set(entries),"UNKNOWN_PUBLISHER_PRESET")
    symbols=[h["symbol"] for h in holdings]
    for id_ in ids:
        record=entries[id_]
        kind="publisher_sitemap" if record["adapter"]=="news_sitemap" else "publisher_rss"
        if id_!="yahoo-finance":
            sources.append(source(id_,kind,record["url"],symbols))
            continue
        for offset in range(0,len(symbols),20):
            members=symbols[offset:offset+20]
            query=urlencode({"s":",".join(members),"region":"US","lang":"en-US"})
            sources.append(source(f"yahoo-finance-{offset//20+1}",kind,record["url"]+"?"+query,members))
    return sources


def validate(req):
    holdings = req["holdings"]
    require(isinstance(holdings, list) and 0 < len(holdings) <= 250, "HOLDINGS_REQUIRED")
    symbols = []
    for h in holdings:
        s = h["symbol"]
        require(isinstance(s,str) and re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,14}",s) and s not in symbols, "INVALID_HOLDING_SYMBOL")
        require(isinstance(h.get("company"),str) and h["company"].strip(), "COMPANY_NAME_REQUIRED")
        for field in ("aliases","industry_terms"):
            require(isinstance(h.get(field,[]),list) and all(isinstance(x,str) and x.strip() for x in h.get(field,[])), "INVALID_MATCH_TERMS")
        if h.get("issuer_cik") is not None: require(re.fullmatch(r"\d{1,10}",str(h["issuer_cik"])) and int(h["issuer_cik"])>0, "INVALID_ISSUER_CIK")
        symbols.append(s)
    require(isinstance(req.get("retention_basis"),str) and req["retention_basis"].strip(), "SOURCE_RETENTION_BASIS_REQUIRED")
    if req["as_of"] != "latest": stamp(req["as_of"])
    days=req.get("lookback_days",60)
    require(type(days) is int and 1<=days<=730,"LOOKBACK_DAYS_OUT_OF_RANGE")
    sources=req["sources"] if "sources" in req else presets(holdings,req.get("publishers"))
    ids=set(); bindings=set()
    require(isinstance(sources,list) and len(sources)<=1200,"SOURCE_LIST_INVALID")
    for src in sources:
        id_,adapter,url,members=(src[k] for k in ("id","adapter","url","symbols"))
        u=urlsplit(url)
        require(isinstance(id_,str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}",id_) and id_ not in ids, "SOURCE_ID_INVALID")
        require(adapter in ADAPTERS and isinstance(members,list) and members and len(set(members))==len(members) and set(members)<=set(symbols), "SOURCE_SCOPE_INVALID")
        require(adapter not in SINGLE or len(members)==1,"ISSUER_SOURCE_MUST_IDENTIFY_ONE_HOLDING")
        require(u.scheme=="https" and u.hostname and not u.username and not u.password and u.port in (443,None) and not u.fragment
                and not re.search(r"(?:api.?key|secret|auth(?:orization)?|token|pass(?:word)?)=",u.query,re.I),"PUBLIC_HTTPS_SOURCE_REQUIRED")
        if adapter in ("sec_submissions","sec_facts"):
            h=holdings[symbols.index(members[0])]
            cik = str(int(h["issuer_cik"])).zfill(10)
            prefix = "submissions" if adapter=="sec_submissions" else "api/xbrl/companyfacts"
            require(url==f"https://data.sec.gov/{prefix}/CIK{cik}.json", "SEC_CIK_SOURCE_URL_MISMATCH")
            require((members[0],adapter) not in bindings,"DUPLICATE_SEC_INPUT")
            bindings.add((members[0],adapter))
        ids.add(id_)
    return holdings,sources


def live_fetch(src):
    if os.environ.get("AI_TRADING_NETWORK_MODE","online").lower() != "online":
        raise ValueError("Network disabled by host mode")
    if src["adapter"].startswith("sec_"):
        agent=os.environ.get("AI_TRADING_SEC_USER_AGENT","")
        require("@" in agent and "\r" not in agent and "\n" not in agent,"SEC_IDENTIFYING_USER_AGENT_REQUIRED")
        time.sleep(.25)
        # Large actual companyfacts payloads exceed the RSS transport's 5MB bound.
        import requests
        from news_sources import validate_url
        validate_url(src["url"])
        with requests.Session() as session:
            session.trust_env=False
            with session.get(src["url"],headers={"User-Agent":agent},timeout=(10,25),stream=True,allow_redirects=False) as resp:
                if resp.status_code!=200:return resp.status_code,b""
                buf=bytearray()
                for chunk in resp.iter_content(65536):
                    buf.extend(chunk)
                    require(len(buf)<=LIMIT,"SOURCE_EXCEEDS_LIMIT")
                return 200,bytes(buf)
    code,_,raw=fetch(src,{},"AITradingAgent portfolio research/1.0")
    return code,raw


def acquire(req, path, imported=None, transport=live_fetch):
    holdings,sources = validate(req)
    path=no_redirects(path)
    require(not path.resolve().is_relative_to(Path(__file__).resolve().parents[1]),"PRIVATE_OUTPUT_OUTSIDE_SKILL_REQUIRED")
    prior = strict_load(bounded_read(safe_path(imported,"captures.json"),LIMIT)) if imported is not None else {}
    if imported is not None:
        require(req["as_of"]!="latest","IMPORTED_CAPTURE_REQUIRES_EXPLICIT_CUTOFF")
        require(isinstance(prior,dict) and set(prior).issubset({s["id"] for s in sources}),"UNDECLARED_IMPORTED_CAPTURE")
    path.mkdir(exist_ok=False,parents=True)
    (path/"raw").mkdir()
    sources=list(sources)
    hmap={h["symbol"]:h for h in holdings}
    discover=imported is None and req.get("discover_issuer_release","sources" not in req)
    listing=[]
    stopped={}
    for src in sources:
        id_=src["id"]; host=urlsplit(src["url"]).hostname
        row={"source_id":id_,"adapter":src["adapter"],"symbols":src["symbols"],"url":src["url"],"status":"unavailable",
             "raw_path":None,"raw_sha256":None,"bytes":None,"checked_at":None,"detail":None}
        if src.get("discovery"):
            origin=src["discovery"]
            previous=next((r for r in listing if r["source_id"]==origin["source_id"]),None)
            require(previous and previous["raw_sha256"]==origin["raw_sha256"],"RELEASE_DISCOVERY_RECEIPT_MISMATCH")
            row["discovered_from"]={"source_id":origin["source_id"],"url":previous["url"],"checked_at":previous["checked_at"],
                                    "raw_path":previous["raw_path"],"raw_sha256":origin["raw_sha256"],"locator":origin["locator"]}
        if imported is not None:
            meta=prior.get(id_)
            if not meta:
                row["detail"]="No imported observation"; listing.append(row);continue
            require(meta["url"]==src["url"],"IMPORTED_SOURCE_URL_MISMATCH")
            row["checked_at"]=iso(meta["observed_at"])
            if meta.get("status")!="ok":
                row["detail"]=str(meta.get("detail","Imported source unavailable"))[:300]; listing.append(row);continue
            name=safe_path(imported,id_+".raw")
            require(not name.is_symlink() and name.is_file() and 0<name.stat().st_size<=LIMIT,"INVALID_IMPORTED_BYTES")
            raw=bounded_read(name,LIMIT)
            require(digest(raw)==meta["sha256"],"IMPORTED_BYTES_DIGEST_MISMATCH")
        else:
            try:
                if host in stopped: raise ValueError(stopped[host])
                code,raw=transport(src)
                row["http_status"]=code
                if code in (403,429):stopped[host]=f"Host previously returned HTTP {code} in this capture"
                require(code==200,f"HTTP {code}")
                require(0<len(raw)<=LIMIT,"EMPTY_OR_OVERSIZED_RESPONSE")
            except Exception as exc:
                row["detail"]=str(exc).split("?")[0][:300]; row["checked_at"]=now(); listing.append(row);continue
            row["checked_at"]=now()
        rel="raw/"+id_+".raw"
        (path/rel).write_bytes(raw)
        row.update(status="ok",raw_path=rel,raw_sha256=digest(raw),bytes=len(raw),detail="Original response bytes retained")
        if discover and src["adapter"]=="ratings_table" and host=="finviz.com":
            try:
                from public_rating_table import discover_release_links
                h=hmap[src["symbols"][0]]
                matches=discover_release_links(raw,h["symbol"],[h["company"],*h.get("aliases",[])])
                row["release_links"]=matches[:5]
                if matches:
                    link=matches[0]["url"]
                    parts=urlsplit(link)
                    require(parts.scheme=="https" and parts.netloc=="finviz.com" and re.fullmatch(r"/news/[0-9]+/[a-zA-Z0-9_-]+/?",parts.path) and not parts.query and not parts.fragment,"UNSUPPORTED_DISCOVERED_SOURCE")
                    new_id="release-"+h["symbol"]
                    if not any(x["id"]==new_id for x in sources):
                        new=source(new_id,"issuer_release",link,[h["symbol"]])
                        new["discovery"]={"source_id":id_,"raw_sha256":row["raw_sha256"],"locator":matches[0]["title"]}
                        sources.append(new)
            except (ValueError,TypeError,KeyError) as exc:
                row["discovery_issue"]=str(exc)[:200]
        listing.append(row)
    asof=now() if req["as_of"]=="latest" else iso(req["as_of"])
    manifest={"version":1,"as_of":asof,"request":dict(req,sources=sources),"source_files":listing}
    write(path/"manifest.json",manifest)
    result=replay(path)
    write(path/"evidence.json",result)
    return result


def rating_events(raw,src,h):
    rows=[]
    for i,r in enumerate(parse_rows(raw)):
        require(r["symbol"]==h["symbol"],"RATINGS_TABLE_SYMBOL_MISMATCH")
        d={k:r[k] for k in ("firm","old","new")}
        action={"upgrade":"upgraded","downgrade":"downgraded","initiated":"initiated","initiation":"initiated","resumed":"resumed",
                "reiterated":"reiterated","reiteration":"reiterated"}.get(r["action"],"unknown")
        d.update(action=action,source_action=r["action"],publication_date=r["at"],time_precision="date_only")
        key="|".join([h["symbol"],r["at"],r["firm"],r["action"]])
        note=f"{r['at']} {r['firm']}: {r['action']}; {r['old'] or 'prior rating unspecified'} to {r['new'] or 'new rating unspecified'}."
        rows.append(event("rating",h["symbol"],None,src["url"],note,"ratings table row "+str(i),d,key))
    return rows


def replay(path):
    path=no_redirects(path)
    m=strict_load(bounded_read(safe_path(path,"manifest.json"),LIMIT))
    require(m.get("version")==1,"UNKNOWN_SOURCE_BUNDLE_VERSION")
    req=m["request"]; holdings,sources=validate(req)
    cutoff=stamp(m["as_of"]); beg=cutoff-timedelta(days=req.get("lookback_days",60))
    require(req["as_of"]=="latest" or cutoff==stamp(req["as_of"]),"MANIFEST_CUTOFF_MISMATCH")
    asof=iso(cutoff); hmap={h["symbol"]:h for h in holdings}
    files=m["source_files"]
    require(len(files)==len(sources) and [r["source_id"] for r in files]==[s["id"] for s in sources],"MANIFEST_SOURCE_LIST_MISMATCH")
    valid={}; evidence={}; accepted={}; observations=[]
    for src,r in zip(sources,files):
        id_=src["id"]
        require((r["adapter"],r["symbols"],r["url"])==(src["adapter"],src["symbols"],src["url"]),"MANIFEST_SOURCE_BINDING_MISMATCH")
        if r["status"]!="ok":
            evidence[id_]=r.get("detail") or "Source unavailable";continue
        rel="raw/"+id_+".raw"; p=safe_path(path,rel)
        require(r["raw_path"]==rel and not p.is_symlink() and p.is_file() and p.resolve().parent==(path/"raw").resolve() and not (path/"raw").is_symlink() and p.stat().st_size==r["bytes"]<=LIMIT,"UNSAFE_OR_CHANGED_RAW_SOURCE")
        raw=bounded_read(p,LIMIT); require(digest(raw)==r["raw_sha256"],"RAW_EVIDENCE_HASH_MISMATCH")
        checked=stamp(r["checked_at"])
        if checked>cutoff or checked<beg:
            evidence[id_]="Source first observed outside requested window"; continue
        valid[id_]=(src,r,raw)
    for src,r,raw in sorted(valid.values(),key=lambda t:t[0]["adapter"]!="sec_submissions"):
        id_=src["id"]; ad=src["adapter"]; hs=[hmap[s] for s in src["symbols"]]; h=hs[0]
        try:
            if ad in ("publisher_rss","publisher_sitemap","issuer_rss"):
                rows=rss(raw,dict(src,source_kind="issuer" if ad=="issuer_rss" else "publisher"),hs,holdings)
            elif ad=="ratings_table": rows=rating_events(raw,src,h)
            elif ad=="issuer_release": rows=release(raw,src,h)
            elif ad=="sec_submissions":
                rows,times=sec_submissions(raw,src,h); accepted[h["symbol"]]=(times,r)
            elif ad=="sec_facts":
                require(h["symbol"] in accepted,"SEC_ACCEPTANCE_INDEX_UNAVAILABLE")
                times,clock_source=accepted[h["symbol"]]
                rows=reported_facts(raw,src,h,times,cutoff)
                for row in rows:
                    row["supporting_evidence"]=[{"source":clock_source["source_id"],"evidence_path":clock_source["raw_path"],"evidence_sha256":clock_source["raw_sha256"],"locator":row["details"]["accession"]}]
            else:raise ValueError("Unknown adapter")
            staged=[]
            for row in rows:
                published=row.get("published_at")
                if published:
                    try: published=iso(published)
                    except (ValueError,TypeError):
                        if isinstance(published,str) and re.fullmatch(r"20\d\d-\d\d-\d\d",published):
                            row["details"]["publication_date"]=date.fromisoformat(published).isoformat()
                        published=None
                civil=row["details"].get("publication_date")
                if civil is not None and not beg.date().isoformat()<=civil<=min(cutoff.date().isoformat(),stamp(r["checked_at"]).date().isoformat()):continue
                if published and not beg<=stamp(published)<=min(cutoff,stamp(r["checked_at"])):continue
                row.update(published_at=published,source=id_,source_url=r["url"],available_at=r["checked_at"],evidence_path=r["raw_path"],evidence_sha256=r["raw_sha256"])
                if ad=="sec_facts":row["available_at"]=iso(max(stamp(row["available_at"]),stamp(clock_source["checked_at"])))
                row["id"]=digest(json.dumps([id_,row["symbol"],row["kind"],row["locator"],row["underlying_event_id"]],separators=(",",":")).encode())[:32]
                staged.append(row)
            observations.extend(staged)
            evidence[id_]=None
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError,IndexError,UnicodeError,ParseError) as exc:
            evidence[id_]=f"Could not interpret source: {str(exc)[:200]}"
    coverage=[]
    for h in holdings:
        for channel in CHANNELS:
            relevant=[s for s in sources if h["symbol"] in s["symbols"] and channel in ADAPTERS[s["adapter"]]]
            good=[s["id"] for s in relevant if evidence[s["id"]] is None]
            failures=[s["id"]+": "+str(evidence[s["id"]]) for s in relevant if evidence[s["id"]] is not None]
            status="partial" if good else ("unavailable" if relevant else "not_checked")
            checked=[r["checked_at"] for r in files if r["source_id"] in (good or [s["id"] for s in relevant]) and r["checked_at"] and stamp(r["checked_at"])<=cutoff]
            details="Bounded public sources examined: "+", ".join(good) if good else "No usable source in scope"
            if failures:details+=". "+"; ".join(failures)
            coverage.append({"symbol":h["symbol"],"channel":channel,"status":status,"checked_at":iso(max(map(stamp,checked))) if checked else None,"detail":details})
    listing=[dict(r,parse_status="parsed" if evidence[r["source_id"]] is None else "unavailable",parse_detail=evidence[r["source_id"]]) for r in files]
    return {"as_of":asof,"coverage":coverage,"source_files":listing,"events":observations,"execution_authorized":False}


def main():
    cli=argparse.ArgumentParser(description=__doc__); sub=cli.add_subparsers(dest="cmd",required=True)
    for verb in ("capture","import","replay"):
        p=sub.add_parser(verb)
        if verb!="replay":p.add_argument("request",type=Path)
        if verb=="import":p.add_argument("source_dir",type=Path)
        p.add_argument("bundle",type=Path)
    a=cli.parse_args()
    if a.cmd=="replay":result=replay(a.bundle)
    else:result=acquire(strict_load(a.request.read_bytes()),a.bundle,getattr(a,"source_dir",None))
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    try:main()
    except (ValueError,KeyError,TypeError,OSError) as exc:sys.exit(str(exc))
