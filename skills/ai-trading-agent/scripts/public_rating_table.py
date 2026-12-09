"""Extract dated, attributed actions from a publicly visible Finviz quote table."""
from datetime import datetime
from html.parser import HTMLParser
import re


def quote_symbol(title):
    match = re.fullmatch(r"([A-Z0-9][A-Z0-9.\-]{0,14})\s+-\s+.+ Stock Price and Quote", title.strip())
    return match[1] if match else None


class RatingTable(HTMLParser):
    """Select the table using its column labels and omit decorative firm initials."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.in_title = False
        self.tables = []
        self.headers_found = 0
        self.rows = []
        self.bad_rows = 0

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "table":
            self.tables.append({"columns": {}, "cells": [], "cell": None, "icon": 0})
        if not self.tables:
            return
        table = self.tables[-1]
        if tag == "tr":
            table["cells"] = []
        if tag in ("td", "th"):
            table["cell"] = []
            table["icon"] = 0
            table["cell_title"] = dict(attrs).get("title")
        if tag == "span" and (table["icon"] or "company-ticker" in dict(attrs).get("class", "").split()):
            table["icon"] += 1

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if self.tables:
            table = self.tables[-1]
            if table["cell"] is not None and not table["icon"]:
                table["cell"].append(data)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if not self.tables:
            return
        table = self.tables[-1]
        if tag == "span" and table["icon"]:
            table["icon"] -= 1
        if tag in ("td", "th") and table["cell"] is not None:
            value = " ".join(" ".join(table["cell"]).split())
            if value.lower() in {"today", "yesterday"} and table["cell_title"]:
                value = table["cell_title"]
            table["cells"].append(value)
            table["cell"] = None
        if tag == "tr":
            cells = table["cells"]
            labels = [cell.lower() for cell in cells]
            fields = ("date", "action", "analyst", "rating change")
            if all(labels.count(field) == 1 for field in fields):
                table["columns"] = {field: labels.index(field) for field in fields}
                self.headers_found += 1
            elif cells and table["columns"]:
                columns = table["columns"]
                if max(columns.values()) >= len(cells):
                    self.bad_rows += 1
                else:
                    self.rows.append({field: cells[index] for field, index in columns.items()})
        if tag == "table":
            self.tables.pop()


def parse_rows(raw):
    """Return original public civil dates without assigning an invented issue time."""
    if len(raw) > 8_000_000:
        raise ValueError("rating page exceeds byte limit")
    parser = RatingTable()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    title = "".join(parser.title).strip()
    symbol = quote_symbol(title)
    if not symbol or parser.headers_found != 1 or parser.bad_rows:
        raise ValueError("issuer identity or public rating table unresolved")
    result = []
    for row in parser.rows:
        at = datetime.strptime(row["date"], "%b %d, %Y").date().isoformat()
        labels = [v.strip() for v in re.split(r"\s*(?:→|->)\s*", row["rating change"])]
        if not row["analyst"] or not row["action"] or len(labels) > 2:
            raise ValueError("unresolved rating action fields")
        result.append({"symbol": symbol, "at": at, "action": row["action"].lower(),
                       "firm": row["analyst"], "old": labels[0] if len(labels) == 2 else None,
                       "new": labels[-1] or None})
    return result


class ReleaseLinks(HTMLParser):
    """Read only rendered link text, its href and the printed wire label."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.rows = []
        self.row = None
        self.field = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "title":
            self.field = "page_title"
        elif tag == "tr" and "data-news-row" in attrs:
            self.row = {"url": "", "title": [], "publisher": []}
        elif self.row is not None:
            if tag == "a" and "tab-link-news" in classes:
                self.row["url"] = attrs.get("href") or ""
                self.field = "title"
            elif tag == "div" and "news-link-right" in classes:
                self.field = "publisher"

    def handle_data(self, value):
        if self.field == "page_title":
            self.title.append(value)
        elif self.row is not None and self.field:
            self.row[self.field].append(value)

    def handle_endtag(self, tag):
        if self.row is not None and tag == "tr":
            self.rows.append(self.row)
            self.row = self.field = None
        elif (tag, self.field) in (("title","page_title"), ("a","title"), ("div","publisher")):
            self.field = None


def discover_release_links(raw, expected_symbol, aliases):
    """Discover issuer-named reported results on the quote page, in displayed order."""
    if len(raw) > 8_000_000:
        raise ValueError("quote page exceeds byte limit")
    parser = ReleaseLinks()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    if quote_symbol("".join(parser.title)) != expected_symbol:
        raise ValueError("earnings discovery quote issuer mismatch")
    names = [re.escape(s.strip()) for s in aliases if isinstance(s, str) and s.strip()]
    if not names:
        return []
    subject = re.compile(r"^(?:" + "|".join(names) + r")\b(?:,? (?:Inc\.?|Corp\.?|Ltd\.?))?,?\s+"
                         r"(?:reports?|reported|announces?|announced|releases?|released|posts?|posted)\b", re.I)
    wires = {"globenewswire", "business wire", "pr newswire", "accesswire", "access newswire", "newsfile", "newsfile corp."}
    matches = []
    seen = set()
    for row in parser.rows:
        title = " ".join(" ".join(row["title"]).split())
        publisher = " ".join(" ".join(row["publisher"]).split()).strip("()")
        href = row["url"]
        if (publisher.casefold() not in wires or href in seen or
                not re.fullmatch(r"/news/[0-9]+/[A-Za-z0-9_-]+/?", href) or not subject.search(title) or
                not re.search(r"\b(?:results|earnings)\b", title, re.I) or
                re.search(r"\b(?:date|upcoming|call|webcast|schedule[ds]?|preview|to (?:release|report)|will report)\b", title, re.I)):
            continue
        matches.append({"url": "https://finviz.com" + href, "title": title, "publisher": publisher})
        seen.add(href)
    return matches
