"""Extract bounded source observations for portfolio-event review. No network operations."""
from datetime import date, datetime
from html.parser import HTMLParser
import math
import re
from urllib.parse import urlsplit

from news_sources import parse_feed, parse_news_sitemap
from point_in_time_data import strict_load
from quant_data_contracts import instant, require, day
from sentiment_toolkit import baseline

RATING = r"(?:Strong Buy|Strong Sell|Market Perform|Outperform|Underperform|Equal[ -]Weight|Overweight|Underweight|Sector Perform|Neutral|Buy|Hold|Sell)"
ACTION = r"(upgrades|downgrades|reiterates|initiates)"
ACT = {"upgrades":"upgraded","downgrades":"downgraded","reiterates":"reiterated","initiates":"initiated"}
PREVIEW = re.compile(r"\b(?:preview|will (?:announce|release|report)|to (?:announce|release|report)|expected to|estimates?|could|rumou?r|what to expect)\b",re.I)
SCHEDULE = re.compile(r"\b(?:announce[sd]? (?:the )?date|(?:date|schedule) (?:of|for)|schedules?|sets? (?:the )?date|earnings (?:call|conference|webcast)|results (?:to be|will be) (?:reported|released))\b",re.I)
RESULT = re.compile(r"\b(?:reports?|reported|announces?|announced|releases?|released|posts?|posted)\b.{0,90}\b(?:earnings|financial results|quarter results|fiscal.{0,18}results)\b",re.I)
GUIDANCE = re.compile(r"\b(raises|raised|lowers|lowered|cuts|withdraws|withdrawn)\s+(?:its\s+)?((?:(?:full[- ]year|quarterly|annual|fiscal|FY|Q[1-4]|20\d\d)\s+){0,3})(?:(EPS|earnings|revenue|sales)\s+)?(?:guidance|outlook|forecast)\b",re.I)


def public_url(value):
    if not isinstance(value,str): return False
    u=urlsplit(value)
    return u.scheme in ("http","https") and bool(u.hostname) and not u.username and not u.password


def mentions(h, text):
    names = [h.get("company",""), *h.get("aliases",[])]
    if any(alias and re.search(r"(?<!\w)"+re.escape(alias)+r"(?!\w)",text,re.I) for alias in names):
        return True
    return bool(re.search(r"(?:\$|\b(?:NASDAQ|NYSE)\s*:\s*)"+re.escape(h["symbol"])+r"(?![A-Za-z0-9.])",text))


def rating_headline(headline, h):
    # Only a direct attributed action on the named subject is actionable. Keep broader coverage partial.
    firm = r"(?P<firm>[A-Z][A-Za-z0-9&'. -]{1,65})"
    subjects = [h["symbol"], h.get("company",""), *h.get("aliases",[])]
    name = "(?:" + "|".join(re.escape(s) for s in subjects if s) + ")"
    pattern = firm + r"\s+" + ACTION + r"\s+" + name + r"\s+to\s+(" + RATING + r")\s+from\s+(" + RATING + r")[.!]?"
    m = re.fullmatch(pattern,headline,re.I)
    if not m or PREVIEW.search(headline) or re.search(r"\b(?:denies|may|could|will|not|says|might)\b",m.group("firm"),re.I):
        return None
    return {"firm":m.group("firm"),"action":ACT[m[2].lower()],"old":m[4],"new":m[3]}


def event(kind, symbol, published, url, excerpt, locator, details, group):
    return {"kind":kind,"symbol":symbol,"published_at":published,"url":url,
            "summary":excerpt[:700],"locator":locator,"details":details,"underlying_event_id":group}


def interpret_headline(head, body, h, primary, published, url, where):
    symbol = h["symbol"]
    story = head + (" — "+body[:480] if body else "")
    group = url
    rows = []
    named = [h["company"], *h.get("aliases",[]), h["symbol"]]
    subject = any(re.match(r"^(?:\$)?"+re.escape(n)+r"(?:,? (?:Inc\.?|Corporation|Corp\.?|Ltd\.?))?[, ]+"
                  r"(?:reports?|announces?|releases?|posts?|raises?|cuts?|lowers?|withdraws?)\b",head,re.I) for n in named)
    scheduled = bool(PREVIEW.search(head) or SCHEDULE.search(head) or (not RESULT.search(head) and PREVIEW.search(body[:240])))
    if subject and not scheduled and RESULT.search(head):
        rows.append(event("earnings",symbol,published,url,story,where,{"metric":None,"actual":None,
                          "comparison":None,"reported_release":True,"source_scope":"issuer" if primary else "reported_by_publisher"},group))
    g = GUIDANCE.search(head)
    if g and subject and not scheduled:
        action = {"raises":"raised","cuts":"lowered","lowers":"lowered","withdraws":"withdrawn"}.get(g[1].lower(),g[1].lower())
        rows.append(event("guidance",symbol,published,url,story,where,{"action":action if primary else "unknown",
                          "reported_action":action,"period":g[2].strip() or None,"metric":g[3] or None},group))
    rating = rating_headline(head,h)
    if rating:
        rows.append(event("rating",symbol,published,url,story,where,rating,group))
    if not rows:
        rows.append(event("material",symbol,published,url,story,where,{"development":head,"impact":"unknown",
                          "confirmed":False,"review_required":True},group))
    polarity = baseline(head, "general")["polarity"]
    if polarity is not None:
        rows.append(event("sentiment",symbol,published,url,head,where,{"polarity":polarity,"basis":"headline_language"},group))
    return rows


WIRE_CREDIT = re.compile(r"\b(Reuters|Associated Press|GlobeNewswire|PR Newswire|Business Wire|Access Newswire|Newsfile Corp)\b", re.I)
DISTRIBUTORS = {"prnewswire.com","globenewswire.com","businesswire.com","accessnewswire.com","newsfilecorp.com","newswire.com"}


def sentiment_attribution(row, src, h, matched):
    aliases = list(dict.fromkeys([h["company"], h["symbol"], *h.get("aliases",[])]))
    data={"basis":"headline_language","matched_issuer_ids":matched,"issuer_aliases":aliases}
    name=row.get("publisher_origin")
    if name: data["publisher_origin"]=name
    if public_url(row.get("publisher_origin_url")): data["publisher_origin_url"]=row["publisher_origin_url"]
    host=(urlsplit(src["url"]).hostname or "").lower()
    credit=WIRE_CREDIT.search(" ".join([name or "",row.get("item_credit",""),row.get("summary","")[:100]]))
    on_wire_domain=any(host==d or host.endswith("."+d) for d in DISTRIBUTORS)
    if row.get("declares_source_feed") or on_wire_domain or credit:
        data["syndicated"]=True
        if credit and not name: data["publisher_origin"]=credit[1]
    return data


def rss(raw, src, holdings, all_holdings=None):
    rows=[]
    reader=parse_news_sitemap if src["adapter"]=="publisher_sitemap" else parse_feed
    for i, row in enumerate(reader(raw,dict(src,include_publication_origin=True))):
        head=row["title"]; url=row["url"]
        if not head or not public_url(url): continue
        matched=sorted(h["symbol"] for h in (all_holdings or holdings) if mentions(h,head)
                       or re.search(r"(?<![A-Za-z0-9.])"+re.escape(h["symbol"])+r"(?![A-Za-z0-9.])",head))
        for h in holdings:
            if src["adapter"]!="issuer_rss" and not mentions(h,head):
                sector = any(re.search(r"(?<!\w)"+re.escape(t)+r"(?!\w)",head,re.I) for t in h.get("industry_terms",[]))
                if sector:
                    rows.append(event("material",h["symbol"],row["published_at"],url,head,f"feed item {i}",
                        {"development":head,"impact":"unknown","confirmed":False,"scope":"industry"},url))
                continue
            observed=interpret_headline(head,row.get("summary",""),h,src["adapter"]=="issuer_rss",
                                        row["published_at"],url,f"feed item {i}")
            for record in observed:
                if record["kind"]=="sentiment":
                    record["details"].update(sentiment_attribution(row,src,h,matched))
            rows.extend(observed)
    return rows


def sec_submissions(raw,src,h):
    data = strict_load(raw)
    require(int(data["cik"])==int(h["issuer_cik"]),"SEC_ISSUER_MISMATCH")
    f=data["filings"]["recent"]; required=("form","accessionNumber","acceptanceDateTime","primaryDocument","filingDate")
    require(all(isinstance(f[k],list) for k in required) and all(isinstance(col,list) and len(col)==len(f["form"]) for col in f.values()),
            "INCOMPLETE_SUBMISSIONS_COLUMNS")
    times={}; rows=[]
    for i, form in enumerate(f["form"]):
        acc=f["accessionNumber"][i]; doc=f["primaryDocument"][i]; stamp=f["acceptanceDateTime"][i]
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}",acc) or not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*",doc):continue
        link=f"https://www.sec.gov/Archives/edgar/data/{int(h['issuer_cik'])}/{acc.replace('-','')}/{doc}"
        times[acc]=(stamp,link)
        items = (f.get("items") or [""]*len(f["form"]))[i]
        if form in ("10-Q","10-K","20-F") or (form=="8-K" and "2.02" in [part.strip() for part in str(items).split(",")]):
            rows.append(event("earnings",h["symbol"],stamp,link,f"{form} filed; review reported results and exhibits.",
                        "filings.recent row "+str(i),{"metric":None,"actual":None,"comparison":None,
                        "metadata_only":True,"clock_basis":"reported SEC acceptance"},acc))
    return rows,times


def reported_facts(raw, src, h, times, cutoff):
    data=strict_load(raw)
    require(int(data["cik"])==int(h["issuer_cik"]),"SEC_FACTS_ISSUER_MISMATCH")
    taxonomy=data["facts"].get("us-gaap",{})
    rows=[]
    for metric,tags,unit in [("diluted EPS",["EarningsPerShareDiluted"],"USD/shares"),
                              ("revenue",["RevenueFromContractWithCustomerExcludingAssessedTax","Revenues"],"USD")]:
        results=[]
        for tag in tags:
            values=taxonomy.get(tag,{}).get("units",{}).get(unit,[])
            vals=[]
            for f in values:
                if f.get("accn") not in times or f.get("form") not in ("10-Q","10-K") or "start" not in f: continue
                stamp,link=times[f["accn"]]
                if not stamp or instant(stamp)>cutoff: continue
                start=date.fromisoformat(day(f["start"])); end=date.fromisoformat(day(f["end"]))
                length=(end-start).days+1
                if not (78<=length<=100 or 345<=length<=380): continue
                if type(f["val"]) not in (int,float) or not math.isfinite(f["val"]): continue
                vals.append((end, start, length, instant(stamp), f["accn"], f["val"], stamp, link))
            if not vals: continue
            newest=max(x[0] for x in vals)
            ends=[x for x in vals if x[0]==newest]
            for length in sorted({x[2] for x in ends}):
                group=[x for x in ends if x[2]==length]
                first_time=min(x[3] for x in group)
                originals=[x for x in group if x[3]==first_time]
                if len({v[5] for v in originals})!=1: continue
                cur=originals[0]
                prior=[x for x in vals if 350<=(cur[0]-x[0]).days<=380 and abs(x[2]-length)<=8 and x[3]<=cur[3]]
                comparison=None; previous_period=None
                if prior:
                    latest=max(x[3] for x in prior)
                    matches=[x for x in prior if x[3]==latest]
                    if len({(x[0],x[1],x[5]) for x in matches})==1:
                        comparison=matches[0][5]; previous_period=matches[0][0].isoformat()
                period=cur[0].isoformat()
                details={"metric":metric,"period":period,"period_start":cur[1].isoformat(),"unit":unit,"basis":"US GAAP",
                         "actual":cur[5],"comparison":comparison,"comparison_kind":"prior_year",
                         "comparison_period":previous_period,"direction":"higher_better","accession":cur[4],
                         "clock_basis":"reported SEC acceptance; first witnessed at capture"}
                sentence=f"{h['symbol']} reported {metric} of {cur[5]:g} {unit} for the period ending {period}."
                if comparison is not None:sentence+=f" Comparable prior-year value: {comparison:g} {unit}."
                results.append(event("earnings",h["symbol"],cur[6],cur[7],sentence,
                               "facts.us-gaap."+tag+".units."+unit+" / "+cur[4]+"/"+cur[1].isoformat()+".."+period,details,cur[4]))
            if results: break
        rows.extend(results)
    return rows


class Article(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headline=None
        self.published=None
        self.blocks=[]
        self.in_title=False
        self.in_block=0
        self.words=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and a.get("property")=="og:title": self.headline=a.get("content")
        if tag=="meta" and (a.get("property")=="article:published_time" or a.get("name") in ("datePublished","pubdate")):
            self.published=a.get("content")
        if tag=="h1": self.in_title=True
        if tag in ("p","li","h2","h3","h4") and not self.in_block: self.in_block=1
    def handle_endtag(self,tag):
        if tag=="h1": self.in_title=False
        if tag in ("p","li","h2","h3","h4") and self.in_block:
            self.blocks.append(" ".join("".join(self.words).split()));self.in_block=0;self.words=[]
    def handle_data(self,data):
        if self.in_title and not self.headline and data.strip(): self.headline=data.strip()
        if self.in_block: self.words.append(data)



SECTION = re.compile(r"^(Full Year|First Quarter|Second Quarter|Third Quarter|Fourth Quarter)\s+(?:Fiscal\s+)?(20\d{2})\s+(Results|Guidance)$",re.I)
NUM = r"(-?\d+(?:\.\d+)?)"
QUARTERS = {"full year":"FY","first quarter":"Q1","second quarter":"Q2","third quarter":"Q3","fourth quarter":"Q4"}


def reported_lines(blocks, h, published, url):
    rows=[]
    period=year=section=quarter=None
    for i,line in enumerate(blocks):
        heading=SECTION.fullmatch(line)
        if heading:
            quarter,year,section=QUARTERS[heading[1].lower()],int(heading[2]),heading[3].lower()
            period=f"FY{year}" if quarter=="FY" else f"{quarter} FY{year}"
            continue
        if not period: continue
        if line in ("Earnings Conference Call and Webcast","About "+h["company"]) or len(line)>1600:
            period=None;continue
        d={"period":period,"comparison":None,"direction":"higher_better"}
        if section=="results":
            matched = re.match(r"^(Non-GAAP|GAAP)\s+net income\b.{0,140}?\bwas\b.{0,60}?, or \$"+NUM+r" per diluted share\b",line,re.I)
            if matched:
                d.update(metric="diluted EPS",unit="USD/share",basis=matched[1].upper(),actual=float(matched[2]))
                prior=re.search(r"compared with .{0,70}?, or \$"+NUM+r" per diluted share,? in (?:the (first|second|third|fourth) quarter of )?(20\d{2})",line,re.I)
                if prior and int(prior[3])==year-1 and (("FY" if not prior[2] else QUARTERS[prior[2].lower()+" quarter"])==quarter):
                    d.update(comparison=float(prior[1]),comparison_kind="prior_year",comparison_period=(f"FY{year-1}" if quarter=="FY" else f"{quarter} FY{year-1}"))
            else:
                matched=re.match(r"^Revenue was \$"+NUM+r" (million|billion)\b",line,re.I)
                if not matched:continue
                d.update(metric="revenue",unit="USD "+matched[2].lower(),basis="issuer reported",actual=float(matched[1]))
            kind="earnings"
        elif section=="guidance":
            res=re.match(r"^Revenue to be between \$"+NUM+r" (million|billion) and \$"+NUM+r" (million|billion)\b",line,re.I)
            eps=re.match(r"^(Non-GAAP|GAAP) diluted EPS\b.{0,120}? to be between \$"+NUM+r" and \$"+NUM+r" per share\b",line,re.I)
            if res and res[2].lower()==res[4].lower():
                d.update(metric="revenue",unit="USD "+res[2].lower(),basis="issuer outlook",low=float(res[1]),high=float(res[3]))
            elif eps:
                d.update(metric="diluted EPS",unit="USD/share",basis=eps[1].upper(),low=float(eps[2]),high=float(eps[3]))
            else:continue
            if d["high"]<d["low"]:continue
            d.update(action="range_issued",actual=None)
            kind="guidance"
        else:continue
        rows.append(event(kind,h["symbol"],published,url,line,f"release block {i}",d,url))
    return rows


def release(raw, src, h):
    body_text=raw.decode("utf-8-sig")
    a=Article();a.feed(body_text);a.close()
    head=a.headline
    require(head and mentions(h,head),"ISSUER_RELEASE_HEADLINE_NOT_MATCHED")
    pub=a.published; civil=None
    # A syndicated page sometimes displays an unsigned civil clock. A separately
    # cited, offset-aware witness may corroborate that clock at matching precision.
    date_line=re.search(r"\|\s*([A-Z][a-z]+ \d{1,2}, 20\d{2}, \d{1,2}:\d{2} [AP]M)",body_text)
    if date_line:
        civil_time=datetime.strptime(date_line[1],"%B %d, %Y, %I:%M %p"); civil=civil_time.date().isoformat()
        witness=src.get("publication_witness")
        if witness and not pub:
            from news_sources import iso, stamp
            from zoneinfo import ZoneInfo
            local=stamp(witness["at"]).astimezone(ZoneInfo(witness["zone"]))
            require(public_url(witness["url"]) and local.replace(tzinfo=None,second=0,microsecond=0)==civil_time,"RELEASE_PUBLICATION_WITNESS_MISMATCH")
            pub=iso(witness["at"])
    body=next((p for p in a.blocks if len(p)>50),"")
    result=interpret_headline(head,body,h,True,pub,src["url"],"issuer release headline")
    if any(row["kind"]=="earnings" for row in result):
        result.extend(reported_lines(a.blocks,h,pub,src["url"]))
    for row in result:
        if civil:row["details"]["publication_date"]=civil
        if src.get("publication_witness") and not a.published:
            row["details"]["publication_witness"]=src["publication_witness"]
        row["details"]["source_scope"]="issuer release; configured original or syndicated copy"
    return result

