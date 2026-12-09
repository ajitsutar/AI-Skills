from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from public_rating_table import discover_release_links, parse_rows


PAGE = """<title>EXA - Example Labs Stock Price and Quote</title>
<table><tr><th>Price</th></tr><tr><td>39</td></tr></table>
<table><tr><th>Date</th><th>Action</th><th>Analyst</th><th>Rating Change</th><th>Price Target Change</th></tr>
<tr><td>Jan 10, 2025</td><td>Upgrade</td><td><span class="company-ticker"><span>A</span></span>Atlas</td><td>Hold → Buy</td><td>$30 → $40</td></tr>
<tr><td>Jan 09, 2025</td><td>Reiterated</td><td>Atlas</td><td>Hold</td><td>$10 → $30</td></tr></table>"""


class PublicRatingsTest(unittest.TestCase):
    def test_reported_release_links_are_issuer_and_wire_specific(self):
        def row(title, url, wire):
            return (f'<tr data-news-row><td><a class="tab-link-news" href="{url}">{title}</a>'
                    f'<div class="news-link-right"><span>({wire})</span></div></td></tr>')
        label = "Example Labs Reports Second Quarter Results"
        url = "/news/100/example-reports-results"
        html = PAGE + "<table>" + "".join(row(*args) for args in [
            (label, url, "PR Newswire"), (label, url, "PR Newswire"),
            ("Another Issuer Reports Quarterly Results", "/news/2/other", "PR Newswire"),
            ("Example Labs Announces Earnings Call Date", "/news/3/calendar", "Business Wire"),
            (label, "https://other.invalid/article", "Business Wire"),
            (label, "/news/5/opinion", "Other commentary")]) + "</table>"
        self.assertEqual(discover_release_links(html.encode(), "EXA", ["Example Labs"]),
                         [{"url":"https://finviz.com"+url, "title":label, "publisher":"PR Newswire"}])
        with self.assertRaises(ValueError):
            discover_release_links(html.encode(), "OTHER", ["Example Labs"])

    def test_relative_label_uses_only_provider_date(self):
        labelled = PAGE.replace("<td>Jan 10, 2025</td>", '<td title="Jan 10, 2025">Today</td>')
        self.assertEqual(parse_rows(labelled.encode())[0]["at"], "2025-01-10")

    def test_dated_literal_actions(self):
        first, second = parse_rows(PAGE.encode())
        self.assertEqual(first, {"symbol":"EXA", "at":"2025-01-10", "firm":"Atlas",
                                 "old":"Hold", "new":"Buy", "action":"upgrade"})
        self.assertEqual((second["action"], second["old"], second["new"]), ("reiterated", None, "Hold"))

    def test_missing_or_ambiguous_table_and_malformed_rows(self):
        for data in (PAGE.replace("Rating Change", "Consensus"), PAGE + PAGE,
                     PAGE.replace("<td>Jan 10, 2025</td>", ""), PAGE.replace("Jan 10, 2025", "today"),
                     PAGE.replace("EXA -", "Unknown -")):
            with self.subTest(page=data[:30]), self.assertRaises(ValueError):
                parse_rows(data.encode())
