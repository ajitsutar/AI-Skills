"""Review a dated portfolio against source-attributed events, with an optional independent assessment."""
import argparse
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from point_in_time_data import strict_load, timestamp
from evidence_storage import bounded_read, safe_path
from quant_data_contracts import digest, finite, instant, require, text
from sentiment_toolkit import ASPECTS, baseline

CHANNEL = {"earnings":"earnings", "guidance":"guidance", "rating":"ratings",
           "material":"material", "sentiment":"sentiment"}
AGE_DAYS = {"earnings":120, "guidance":120, "ratings":30, "material":7, "sentiment":7}
ACTIONS = {"BUY", "HOLD", "SELL"}
SENTIMENT_SUBJECTS = dict(ASPECTS, demand=r"\b(demand|orders?|customers?)\b",
                          operations=r"\b(output|capacity|production|shipments?)\b",
                          share_price=r"\b(shares?|stock|price)\b")
AMBIGUOUS_HEADLINE = re.compile(r"\b(?:could|may|might|rumou?r|reportedly|allegedly|while|amid|but|despite|after|"
                                r"as|and|versus|vs|rival|according to|press release|globenewswire|business wire|"
                                r"associated press|pr newswire|via)\b|[?!;]",re.I)
ISSUER_PREFIX_WORDS = set(("s the its a an first second third fourth last this next q1 q2 q3 q4 fy gaap adjusted "
                          "full year quarter quarterly annual new recent domestic global customer chip "
                          "reports reported posts posted sees saw faces records signals announces flags shows "
                          "suffers warns of expects lifts raises cuts lower lowered weak strong higher lower "
                          "improved declining softer slowing falling expanding weaker stronger").split())
RATINGS = {"strong sell":0, "sell":1, "underperform":1, "underweight":1, "reduce":1,
           "hold":2, "neutral":2, "equal weight":2, "market perform":2, "sector perform":2,
           "overweight":3, "outperform":3, "buy":3, "accumulate":3, "strong buy":4}
FACT_FIELDS = {
    "earnings": ("metric","period","unit","basis","actual","comparison","comparison_kind","comparison_at",
                 "comparison_basis","comparison_unit","comparison_period","direction","actual_at"),
    "guidance": ("metric","period","unit","basis","actual","comparison","comparison_kind","comparison_at",
                 "comparison_basis","comparison_unit","comparison_period","direction","action","actual_at"),
    "rating": ("firm","old","new","action","analyst"),
    "material": ("development","event_at"),
    "sentiment": (),
}


def same_keys(row, required, optional=()):
    require(isinstance(row,dict) and set(required) <= row.keys() <= set(required) | set(optional),
            "INVALID_FIELDS: " + ", ".join(required))


def items(rows, label):
    require(isinstance(rows,list),label)
    return rows


def normalized(value):
    return " ".join(value.strip().casefold().replace("_"," ").replace("-"," ").split()) if isinstance(value,str) else ""


def alias_value(row, key):
    value = row.get(key)
    return value.strip() if isinstance(value,str) and value.strip() else None


def comparable_prior_year(current, previous):
    if not isinstance(previous,str):
        return False
    try:
        return 350 <= (date.fromisoformat(current) - date.fromisoformat(previous)).days <= 380
    except ValueError:
        pass
    current_year, previous_year = re.findall(r"\d{4}",current), re.findall(r"\d{4}",previous)
    return (len(current_year)==len(previous_year)==1 and int(current_year[0])==int(previous_year[0])+1
            and current.replace(current_year[0],"YYYY")==previous.replace(previous_year[0],"YYYY"))


def mandate_at(plan):
    same_keys(plan, ["as_of","sleeves"], ["max_age_days","coverage_max_age_hours"])
    cutoff = instant(plan["as_of"])
    ages = dict(AGE_DAYS)
    overrides = plan.get("max_age_days",{})
    require(isinstance(overrides,dict) and overrides.keys() <= ages.keys(), "UNKNOWN_AGE_SETTING")
    ages.update(overrides)
    require(all(type(value) is int and 0 < value <= 3660 for value in ages.values()), "INVALID_AGE_DAYS")
    polling = plan.get("coverage_max_age_hours",48)
    require(type(polling) is int and 0 < polling <= 8760, "INVALID_COVERAGE_MAX_AGE")
    sleeves = []
    ids = set()
    for row in items(plan["sleeves"],"SLEEVES_REQUIRED"):
        same_keys(row,["id","mandate","next_review_at","positions"])
        sid = text(row["id"],"SLEEVE_ID")
        require(sid not in ids and row["mandate"] in {"discretionary","rules_only"}, "INVALID_SLEEVE")
        ids.add(sid)
        if row["next_review_at"] is not None:
            timestamp(row["next_review_at"])
        positions = [text(name,"SYMBOL") for name in items(row["positions"],"POSITIONS_LIST")]
        require(positions and len(positions)==len(set(positions)), "EMPTY_OR_DUPLICATE_SLEEVE_POSITIONS")
        sleeves.append(dict(row,positions=positions))
    require(sleeves,"AT_LEAST_ONE_SLEEVE")
    return cutoff,ages,polling,sleeves


def score_event(event):
    d = event["details"]
    kind = event["kind"]
    if kind in {"earnings","guidance"}:
        action = normalized(d.get("action"))
        if kind == "guidance" and action in {"withdrawn","reaffirmed","maintained","unchanged"}:
            return 0,"Reported guidance " + action + ". The resulting directional change is uncertain."
        if not all(alias_value(d,k) for k in ("metric","period")):
            return 0,"Missing reported metric or fiscal period."
        sense = normalized(d.get("direction"))
        if not sense and normalized(d["metric"]) in {"eps","diluted eps","adjusted eps","revenue","revenues","sales","earnings per share"}:
            sense = "higher better"
        if sense not in {"higher better","lower better"}:
            return 0,"Direction of an increase in this metric was unspecified."
        if kind == "guidance" and action in {"raised","lowered"} and not all(finite(d.get(k)) for k in ("actual","comparison")):
            direction = 1 if action=="raised" else -1
            return direction if sense=="higher better" else -direction, "Issuer guidance explicitly " + action + "."
        if not all(finite(d.get(k)) for k in ("actual","comparison")) or not all(alias_value(d,k) for k in ("unit","basis")):
            return 0,"A comparable numeric actual, reference, basis or unit is missing."
        if any(d.get("comparison_"+k,d[k]) != d[k] for k in ("unit","basis")):
            return 0,"Reported measure and comparator have different units or accounting bases."
        ref = d.get("comparison_kind")
        expected = {"earnings":{"consensus","prior_year"},"guidance":{"prior_guidance"}}[kind]
        if ref not in expected or (ref != "prior_year" and d.get("comparison_period",d["period"]) != d["period"]):
            return 0,"The comparison type or fiscal periods do not support this directional claim."
        if ref=="prior_year" and not comparable_prior_year(d["period"], d.get("comparison_period")):
            return 0,"The reference lacks a comparable fiscal period a year earlier."
        if ref == "consensus":
            if not event["published_at"] or not d.get("comparison_at") or instant(d["comparison_at"]) >= instant(event["published_at"]):
                return 0,"A comparable consensus witnessed before the release is unavailable."
        if ref != "consensus" and d.get("comparison_at"):
            earlier = instant(d["comparison_at"])
            precedes = (earlier < instant(event["published_at"]) if event["published_at"] else
                        earlier.date() < date.fromisoformat(d["publication_date"]))
            if not precedes:
                return 0,"The comparator does not precede the current release."
        direct = (d["actual"]>d["comparison"]) - (d["actual"]<d["comparison"])
        if kind == "guidance" and action in {"raised","lowered"} and direct != (1 if action=="raised" else -1):
            return 0,"The stated change conflicts with the supplied guidance numbers."
        return direct if sense=="higher better" else -direct, (
            f"{d['metric']} for {d['period']}: {d['actual']} against {d['comparison']} "
            f"({ref.replace('_',' ')}, {d['basis']}, {d['unit']}).")
    if kind == "rating":
        firm, old, new = (alias_value(d,k) for k in ("firm","old","new"))
        action = normalized(d.get("action"))
        if not firm or not old or not new or normalized(old)==normalized(new) or action not in {"upgrade","upgraded","downgrade","downgraded"}:
            return 0,"No attributable directional change with distinct old and new ratings."
        direction = 1 if action.startswith("upgrade") else -1
        before,after = RATINGS.get(normalized(old)),RATINGS.get(normalized(new))
        if before is not None and after is not None and ((after-before)*direction<=0):
            return 0,"Rating labels do not corroborate the stated direction on the recognized scale."
        return direction,f"{firm} reported {action} from {old} to {new}."
    if kind == "material":
        label = alias_value(d,"development")
        if d.get("confirmed") is not True or not label or d.get("impact") not in {"positive","negative"}:
            return 0,"The development or its directional material impact is unconfirmed."
        return (1 if d["impact"]=="positive" else -1),label
    p = d.get("polarity")
    if not finite(p) or not -1 <= p <= 1:
        return 0,"Source sentiment is unscored."
    return (p>0)-(p<0),f"Supporting sentiment polarity {p:g}."


def event_record(row, cutoff, snapshot, ages):
    for key in ("id","symbol","source"):
        text(row[key], "EVENT_" + key.upper())
    require(isinstance(row["summary"],str) and row["summary"].strip(),"EVENT_SUMMARY")
    kind = row["kind"]
    require(kind in CHANNEL and isinstance(row["details"],dict), "EVENT_DETAILS_REQUIRED")
    url = urlsplit(text(row["url"],"SOURCE_URL_REQUIRED"))
    require(url.scheme in ("http","https") and url.hostname and not url.username and not url.password,
            "INVALID_SOURCE_URL")
    value = row["evidence_sha256"]
    require(isinstance(value,str) and len(value)==64 and all(ch in "0123456789abcdef" for ch in value), "SOURCE_SHA256_REQUIRED")
    pub = instant(row["published_at"]) if row["published_at"] else None
    avail = instant(row["available_at"]) if row["available_at"] else None
    civil = row["details"].get("publication_date")
    civil = date.fromisoformat(civil) if civil else None
    if (avail and avail > snapshot) or (pub and pub > snapshot) or (civil and civil > snapshot.date()):
        state = "future"
    elif avail and not pub and civil and civil <= avail.date():
        state = "stale" if (cutoff.date() - civil).days >= ages[CHANNEL[kind]] else "publication_date_only"
    elif not pub or not avail or pub>avail:
        state = "clock_unknown"
    elif cutoff - pub > timedelta(days=ages[CHANNEL[kind]]):
        state = "stale"
    else:
        state = "fresh"
    raw = {k:row[k] for k in ("id","symbol","kind","published_at","available_at","source","url","evidence_sha256","summary")}
    for key in ("evidence_path","locator","underlying_event_id","source_url"):
        if row.get(key) is not None:
            raw[key] = row[key]
    facts = {k:row["details"][k] for k in FACT_FIELDS[kind] if k in row["details"]}
    for key in ("accession","time_precision","source_action","scope","source_scope","reported_action",
                "publication_witness","period_start","low","high","reported_release","metadata_only","clock_basis",
                "publisher_origin","publisher_origin_url"):
        if key in row["details"]:
            facts[key] = row["details"][key]
    if row.get("supporting_evidence"):
        raw["supporting_evidence"] = [{k:s[k] for k in ("source","evidence_path","evidence_sha256","locator") if k in s}
                                      for s in items(row["supporting_evidence"],"SUPPORTING_EVIDENCE_LIST")]
    if civil:
        facts["publication_date"] = civil.isoformat()
    raw.update(facts=facts,availability=state)
    return raw


def inventory(plan, evidence):
    cutoff, ages, polling, sleeves = mandate_at(plan)
    names = {sym for sleeve in sleeves for sym in sleeve["positions"]}
    snapshot = instant(evidence["as_of"])
    require(snapshot <= cutoff, "SOURCE_SNAPSHOT_AFTER_MANDATE")
    rows, originals, exclusions = [], {}, []
    for row in items(evidence["events"],"EVENT_LIST"):
        require(isinstance(row,dict) and row.get("symbol") in names,"EVENT_OUTSIDE_PORTFOLIO")
        item = event_record(row,cutoff,snapshot,ages)
        eid = item["id"]
        require(eid not in originals, "DUPLICATE_EVENT_ID")
        originals[eid] = row
        if item["availability"] in {"future","clock_unknown"}:
            exclusions.append({k:item[k] for k in ("id","symbol","availability")})
        else:
            rows.append(item)
    checked = []
    for row in items(evidence["coverage"], "COVERAGE_LIST"):
        require(row["symbol"] in names and row["channel"] in ages, "COVERAGE_OUTSIDE_PORTFOLIO")
        require(row["status"] in {"checked","partial","unavailable","not_checked"}, "UNKNOWN_COVERAGE_STATUS")
        detail = text(row["detail"],"COVERAGE_REASON")
        when = instant(row["checked_at"]) if row["checked_at"] else None
        if when and when>snapshot:
            exclusions.append({"symbol":row["symbol"],"channel":row["channel"],"availability":"future_coverage"})
            continue
        state = ("unwitnessed" if not when else "stale" if cutoff-when>timedelta(hours=polling) else row["status"])
        entry = {k:row[k] for k in ("source_id","source","url","evidence_path","evidence_sha256","locator") if row.get(k)}
        entry.update(symbol=row["symbol"],channel=row["channel"],status=state,source_status=row["status"],
                     checked_at=row["checked_at"],detail=detail)
        checked.append(entry)
    for name in sorted(names):
        for channel in ages:
            if not any(r["symbol"]==name and r["channel"]==channel for r in checked):
                checked.append(dict(symbol=name,channel=channel,status="not_checked",source_status="not_checked",
                                    checked_at=None,detail="No source coverage receipt supplied."))
    source_files = []
    for item in items(evidence.get("source_files",[]),"SOURCE_FILES_LIST"):
        require(isinstance(item,dict),"INVALID_SOURCE_FILE")
        if "symbols" in item:
            require(isinstance(item["symbols"],list) and set(item["symbols"])<=names,"SOURCE_FILE_OUTSIDE_PORTFOLIO")
        if item.get("checked_at") and instant(item["checked_at"])>snapshot:
            exclusions.append({"source_id":item.get("source_id"),"availability":"future_capture"})
            continue
        source_files.append({k:item[k] for k in ("source_id","adapter","symbols","url","status","checked_at",
                                                 "raw_path","raw_sha256","bytes","detail","parse_status","parse_detail") if k in item})
    packet = {"as_of":timestamp(plan["as_of"]),"source_as_of":timestamp(evidence["as_of"]),"sleeves":sleeves,
              "source_input_sha256":digest(evidence),"source_files":source_files,
              "freshness":{"max_age_days":ages,"coverage_max_age_hours":polling},
              "sources":sorted(rows,key=lambda r:(r["symbol"],r["id"])),"coverage":checked,"exclusions":exclusions}
    return packet,originals


def eligible_clock(row):
    return row["availability"] in {"fresh","publication_date_only"}


def publication_day(row):
    if row["published_at"]:
        return instant(row["published_at"]).date()
    return date.fromisoformat(row["facts"]["publication_date"])


def selected_events(facts):
    # The newest rating from each firm supersedes its earlier rating. A new reported
    # earnings release supersedes earlier earnings; a newly dated origin can still conflict.
    groups = {}
    for row in facts:
        if not eligible_clock(row):
            continue
        d, kind = row["facts"], row["kind"]
        if kind == "rating":
            key = (kind,normalized(d.get("firm")) or row["id"])
        elif kind in {"earnings","guidance"}:
            # A scheduled earnings call or undated anticipation is not a new result.
            if not finite(d.get("actual")) and d.get("reported_release") is not True and not (
                    kind=="guidance" and normalized(d.get("action")) in
                    {"raised","lowered","withdrawn","reaffirmed","maintained","unchanged","range issued"}):
                continue
            key = (kind,)
        else:
            key = (kind,row.get("underlying_event_id",row["id"]))
        groups.setdefault(key,[]).append(row)
    chosen = []
    for group in groups.values():
        last_day = max(map(publication_day,group))
        same_day = [r for r in group if publication_day(r)==last_day]
        if any(r["published_at"] is None for r in same_day):
            chosen.extend(same_day)
        else:
            latest = max(instant(r["published_at"]) for r in same_day)
            chosen.extend(r for r in same_day if instant(r["published_at"])==latest)
    return chosen


def attributed_pair(first, second):
    if first["kind"] == second["kind"] or first["url"] == second["url"]:
        return False
    if first.get("underlying_event_id") and first["underlying_event_id"] == second.get("underlying_event_id"):
        return False
    def origin(row):
        if row["kind"] in {"earnings","guidance"}:
            return "issuer:" + row["symbol"]
        return normalized(row["facts"].get("firm") or row["source"])
    return origin(first) != origin(second)


def publisher_domain(url):
    host = (urlsplit(url).hostname or "").casefold().rstrip(".")
    parts = host.split(".")
    if len(parts)<2:
        return None
    # Same suffix collisions suppress a pairing when registry information is uncertain.
    return ".".join(parts[-2:])


def opposing_headline(event, packet, direction):
    details, title = event["details"], event["summary"].strip()
    polarity = details.get("polarity")
    if (details.get("basis")!="headline_language" or details.get("matched_issuer_ids")!=[event["symbol"]]
            or not finite(polarity) or not 0.5<=polarity*direction<=1 or AMBIGUOUS_HEADLINE.search(title)
            or details.get("syndicated") or details.get("syndication_declared") or not event.get("underlying_event_id")):
        return None
    aliases = details.get("issuer_aliases")
    if not isinstance(aliases,list) or not aliases or not all(isinstance(alias,str) and alias for alias in aliases):
        return None
    subject = re.match(r"^\$?(?:"+"|".join(re.escape(a) for a in sorted(aliases,key=len,reverse=True))+r")(?!\w)",title,re.I)
    if not subject:
        return None
    clause = title[subject.end():].strip()
    if not clause or re.search(r"[.!?]\s+\w|[/|]",clause):
        return None
    topics = [name for name,pattern in SENTIMENT_SUBJECTS.items() if re.search(pattern,clause,re.I)]
    if len(topics)!=1:
        return None
    topic_at = re.search(SENTIMENT_SUBJECTS[topics[0]],clause,re.I).start()
    before_topic = re.findall(r"[a-z]+\d*",clause[:topic_at].casefold())
    if any(token not in ISSUER_PREFIX_WORDS for token in before_topic):
        return None
    measured = baseline(clause,topics[0])
    if not measured["hits"] or any(h["sign"]!=direction for h in measured["hits"]):
        return None
    source = [r for r in packet["source_files"] if r.get("source_id")==event["source"]]
    if len(source)!=1:
        return None
    source = source[0]
    if (source.get("adapter") not in {"publisher_rss","publisher_sitemap"} or source.get("status")!="ok" or source.get("parse_status")!="parsed"
            or source.get("raw_sha256")!=event["evidence_sha256"] or event["symbol"] not in source.get("symbols",[])
            or not source.get("checked_at") or
            instant(packet["as_of"])-instant(source["checked_at"])>timedelta(hours=packet["freshness"]["coverage_max_age_hours"])):
        return None
    domain = publisher_domain(source["url"])
    if not domain or domain in {"google.com","yahoo.com","msn.com"} or domain!=publisher_domain(event["url"]):
        return None
    if details.get("publisher_origin_url") and publisher_domain(details["publisher_origin_url"])!=domain:
        return None
    keys = {("domain",domain),("id",event["source"]),("event",event["underlying_event_id"]),("hash",event["evidence_sha256"]),
            ("title"," ".join(re.findall(r"\w+",title.casefold()))),("topic",topics[0])}
    if isinstance(details.get("publisher_origin"),str) and details["publisher_origin"].strip():
        keys.add(("origin",normalized(details["publisher_origin"])))
    return keys


def sentiment_veto(rows, packet, originals, primary, direction):
    primary_events = {r.get("underlying_event_id") for _,r in primary}
    primary_urls = {r["url"].split("?")[0].split("#")[0] for _,r in primary}
    qualifying = []
    for row in rows:
        if row["kind"]!="sentiment" or not eligible_clock(row):
            continue
        if row.get("underlying_event_id") in primary_events or row["url"].split("?")[0].split("#")[0] in primary_urls:
            continue
        keys = opposing_headline(originals[row["id"]],packet,direction)
        if keys:
            for prev_id,prev_keys in qualifying:
                if keys.isdisjoint(prev_keys):
                    return [prev_id,row["id"]]
            qualifying.append((row["id"],keys))
    return []


def evaluate_position(symbol, packet, originals):
    facts = [row for row in packet["sources"] if row["symbol"]==symbol]
    coverage = [row for row in packet["coverage"] if row["symbol"]==symbol]
    latest = {}
    for receipt in coverage:
        key = (receipt["channel"],receipt.get("source_id") or receipt.get("source") or receipt.get("url"))
        when = instant(receipt["checked_at"]) if receipt["checked_at"] else None
        if when is None:
            continue
        if key not in latest or when > latest[key][0]:
            latest[key] = (when,[receipt["status"]])
        elif when == latest[key][0]:
            latest[key][1].append(receipt["status"])
    usable = {key[0] for key,(_,statuses) in latest.items() if all(s in {"checked","partial"} for s in statuses)}
    considered = []
    votes = []
    latest_events = selected_events(facts)
    for row in latest_events:
        direction, reason = score_event(originals[row["id"]])
        counted = bool(direction and row["kind"]!="sentiment" and CHANNEL[row["kind"]] in usable)
        considered.append({"id":row["id"],"kind":row["kind"],"published_at":row["published_at"],
                           "direction":direction,"counts_for_corroboration":counted,"rationale":reason})
        if counted:
            votes.append((direction,row))
    directions = {n for n,_ in votes}
    corroborated = any(attributed_pair(a,b) for i,(_,a) in enumerate(votes) for _,b in votes[i+1:])
    if len(directions)>1:
        view,confidence,reason = "HOLD","conflicting","Fresh directional evidence disagrees."
    elif corroborated:
        view = "BUY" if directions=={1} else "SELL"
        confidence = "corroborated"
        reason = "Distinct, separately attributed event types agree."
    else:
        view,confidence,reason = "HOLD","insufficient","Insufficient fresh, separately attributable directional evidence."
    prior_view = view
    veto_ids = []
    if view in {"BUY","SELL"} and "sentiment" in usable:
        veto_ids = sentiment_veto(latest_events,packet,originals,votes,-1 if view=="BUY" else 1)
        if veto_ids:
            view,confidence = "HOLD","conflicting"
            reason = ("Two fresh, independently sourced issuer headlines on different subjects oppose the "
                      + prior_view + " evidence. Review their original reports before changing exposure.")
    return {"symbol":symbol,"model_view":view,"confidence":confidence,"rationale":reason,
            "view_before_sentiment":prior_view,"sentiment_veto_evidence_ids":veto_ids,
            "evidence_ids":[v["id"] for v in considered],"considered":considered,
            "stale_evidence_ids":[r["id"] for r in facts if r["availability"]=="stale"],"coverage":coverage}


def verified_bundle(bundle, evidence):
    from portfolio_event_sources import replay
    require(bundle is not None,"RAW_CITATIONS_REQUIRE_BUNDLE")
    require(digest(replay(bundle))==digest(evidence),"SOURCE_BUNDLE_EVIDENCE_MISMATCH")
    manifest = strict_load(bounded_read(safe_path(bundle,"manifest.json"),8_000_000))
    return {row["symbol"]:row for row in manifest["request"]["holdings"]}


def printed_day(excerpt, claimed):
    local_day = datetime.fromisoformat(claimed.replace("Z","+00:00")).date()
    forms = [local_day.isoformat(), str(local_day.day) + " " + local_day.strftime("%b %Y")]
    for month in [local_day.strftime("%B"),local_day.strftime("%b")]:
        forms.extend([f"{month} {local_day.day}, {local_day.year}",f"{month} {local_day.day:02}, {local_day.year}",
                      f"{local_day.day:02} {month} {local_day.year}"])
    return any(re.search(r"(?<!\w)"+re.escape(s)+r"(?![\d])",excerpt,re.I) for s in forms)


def raw_citation(ref, symbol, bundle, holdings, packet):
    from portfolio_raw_view import inspect
    same_keys(ref,["source_id","sha256","excerpt","published_at","publication_basis"],["format","offset","locator"])
    sid = text(ref["source_id"],"RAW_SOURCE_ID")
    sources = [s for s in packet["source_files"] if s["source_id"]==sid and s["status"]=="ok"]
    require(len(sources)==1 and symbol in sources[0]["symbols"],"RAW_SOURCE_OUTSIDE_ISSUER_OR_CUTOFF")
    src = sources[0]
    require(ref["sha256"]==src["raw_sha256"],"RAW_SOURCE_DIGEST_MISMATCH")
    excerpt = text(ref["excerpt"],"RAW_LITERAL_EXCERPT_REQUIRED")
    require(12<=len(excerpt)<=256,"RAW_LITERAL_EXCERPT_LENGTH_12_TO_256")
    off = ref.get("offset",0)
    sample = inspect(bundle,src["raw_path"],ref["sha256"],view=ref.get("format","text"),find=excerpt,offset=off,limit=1000)
    hit = sample["match_offset"]
    require(hit is not None and sample["text"][hit-sample["offset"]:hit-sample["offset"]+len(excerpt)]==excerpt,
            "RAW_LITERAL_EXCERPT_MISSING")
    observed = instant(sample["observed_at"])
    cutoff = instant(packet["as_of"])
    require(observed<=instant(packet["source_as_of"])<=cutoff,"RAW_OBSERVATION_AFTER_CUTOFF")
    identity = holdings[symbol]
    terms = [term for term in [identity["company"],*identity.get("aliases",[])] if term.casefold()!=symbol.casefold()]
    named = any(re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)",excerpt,re.I) for term in terms)
    named = named or bool(re.search(r"(?:\$|\b(?:NYSE|NASDAQ)\s*:\s*)"+re.escape(symbol)+r"(?![\w.])",excerpt))
    sec_issuer = (src["adapter"] in {"sec_facts","sec_submissions"} and src.get("parse_status")=="parsed"
                  and src["symbols"]==[symbol] and identity.get("issuer_cik"))
    require(named or sec_issuer,"RAW_EXCERPT_NEEDS_ISSUER_ATTRIBUTION")
    basis = ref["publication_basis"]
    if basis=="reviewer_attributed":
        pub = instant(ref["published_at"])
        require(pub<=observed and printed_day(excerpt,ref["published_at"]),"RAW_PUBLICATION_FUTURE_OR_DATE_ABSENT")
        # The bytes establish at most a civil day unless the literal timestamp appears.
        exact = ref["published_at"] in excerpt
        age = packet["freshness"]["max_age_days"]["material"]
        fresh = (cutoff-pub<=timedelta(days=age) if exact else
                 (cutoff.date()-pub.date()).days < age)
        precision = "literal timestamp" if exact else "literal civil date; intraday time supplied by reviewer"
    else:
        require(basis=="first_observed" and ref["published_at"] is None,"INVALID_RAW_PUBLICATION_BASIS")
        fresh = False
        precision = "first witnessed by capture; source publication age unknown"
    return dict(ref,observed_at=sample["observed_at"],url=sample["url"],evidence_path=sample["raw_path"],
                matched_offset=hit,verified_format=sample["format"],publication_precision=precision,
                fresh_for_direction=fresh)


def review(plan, evidence, independent=None, evidence_only=False, bundle=None):
    require(not (evidence_only and independent is not None), "BLIND_PACKET_CANNOT_INCLUDE_ASSESSMENT")
    packet,originals = inventory(plan,evidence)
    pin = digest(packet)
    if evidence_only:
        return {"evidence_packet_sha256":pin,"packet":packet}
    sleeves = []
    decisions = {}
    if independent is not None:
        same_keys(independent,["reviewer","as_of","evidence_packet_sha256","decisions"])
        text(independent["reviewer"],"REVIEWER_REQUIRED")
        require(instant(independent["as_of"])==instant(packet["as_of"]) and independent["evidence_packet_sha256"]==pin,
                "ASSESSMENT_PACKET_MISMATCH")
        holdings = None
        for row in items(independent["decisions"],"DECISIONS_LIST"):
            same_keys(row,["sleeve_id","symbol","recommendation","rationale","evidence_ids"],["raw_citations"])
            key = (text(row["sleeve_id"],"SLEEVE_ID"),text(row["symbol"],"SYMBOL"))
            require(key not in decisions and row["recommendation"] in ACTIONS,"INVALID_OR_DUPLICATE_AUTHOR_DECISION")
            text(row["rationale"],"INDEPENDENT_RATIONALE_REQUIRED")
            refs = items(row["evidence_ids"],"CITATIONS_LIST")
            available = {r["id"]:r for r in packet["sources"] if r["symbol"]==row["symbol"]}
            require(all(isinstance(ref,str) and ref in available for ref in refs) and len(set(refs))==len(refs),
                    "INVALID_OR_CROSS_ISSUER_CITATION")
            fresh = {eid for eid,r in available.items() if eligible_clock(r)}
            raw_refs = items(row.get("raw_citations",[]),"RAW_CITATIONS_LIST")
            verified = []
            if raw_refs:
                if holdings is None:
                    holdings = verified_bundle(bundle,evidence)
                require(row["symbol"] in holdings,"RAW_SOURCE_OUTSIDE_ISSUER_OR_CUTOFF")
                verified = [raw_citation(r,row["symbol"],bundle,holdings,packet) for r in raw_refs]
            fresh_ref = bool(fresh.intersection(refs)) or any(r["fresh_for_direction"] for r in verified)
            require(row["recommendation"]=="HOLD" or fresh_ref, "DIRECTION_NEEDS_FRESH_CITATION")
            require(refs or verified or not fresh, "CITE_AVAILABLE_EVIDENCE_OR_DECLARE_NO_DATA")
            decisions[key] = dict(row,verified_raw_citations=verified) if verified else row
        expected = {(s["id"],sym) for s in packet["sleeves"] for sym in s["positions"]}
        require(set(decisions)==expected,"AUTHOR_MUST_COVER_ALL_SLEEVE_POSITIONS")
    for sleeve in packet["sleeves"]:
        positions = []
        rules_only = sleeve["mandate"] == "rules_only"
        for symbol in sleeve["positions"]:
            result = evaluate_position(symbol,packet,originals)
            result["recommendation"] = "HOLD" if rules_only else result["model_view"]
            result["mandate_disposition"] = ("Monitor until the scheduled strategy review; apply its registered rules there."
                                             if rules_only else "Research input for discretionary review.")
            authored = decisions.get((sleeve["id"],symbol))
            if authored:
                result.update(independent_assessment=dict(authored,reviewer=independent["reviewer"]),
                              views_disagree=authored["recommendation"]!=result["model_view"],
                              independent_mandate_recommendation="HOLD" if rules_only else authored["recommendation"])
            positions.append(result)
        sleeves.append(dict(sleeve,positions=positions))
    return {"as_of":packet["as_of"],"sleeves":sleeves,"evidence_packet_sha256":pin,
            "sources":packet["sources"],"source_files":packet["source_files"],"exclusions":packet["exclusions"],
            "execution_authorized":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mandate",type=Path)
    parser.add_argument("evidence",type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--evidence-only",action="store_true")
    mode.add_argument("--assessment",type=Path)
    parser.add_argument("--bundle",type=Path,help="Verified source bundle for literal raw citations in an independent assessment.")
    args = parser.parse_args()
    try:
        independent = strict_load(args.assessment.read_bytes()) if args.assessment else None
        result = review(strict_load(args.mandate.read_bytes()), strict_load(args.evidence.read_bytes()),
                        independent, args.evidence_only, args.bundle)
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as error:
        parser.exit(2,f"{error}\n")
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
