"""Offline synthetic news intake checks. No real wire, secrets or clock waits."""
import contextlib
from datetime import datetime, timezone
from email.message import Message
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import news_intake as news


def at(second):
    return f"2032-03-02T18:20:{second:02d}Z"


def wire(key=40, article=99000001, second=1):
    return dict(id=key, source="Benzinga_Wire", title="  Fictional firm **raises** outlook ",
                published=at(second), fetched_at=at(second + 1),
                link=f"https://www.benzinga.com/news/32/03/{article}/fictional")


def direct():
    return dict(id=99000001, title=wire()["title"], created="Tue, 02 Mar 2032 14:20:01 -0400")


def socket_item(action="created"):
    return dict(kind="news", id="outer", data=dict(id=99000001, action=action,
                timestamp=at(2), content=direct()))


class NormalizerTest(unittest.TestCase):
    def test_shared_id_and_exact_title(self):
        for source, item, expected in (("instnews", wire(), "unknown"),
                                        ("benzinga_rest", direct(), "unknown"),
                                        ("benzinga_ws", socket_item("CREATED"), "created")):
            self.assertEqual(news.normalize(source, item, at(3)), dict(
                source="instnews" if source == "instnews" else "benzinga",
                title=wire()["title"], article_id="99000001", published_at=at(1),
                received_at=at(3), action=expected))

    def test_correction_is_not_a_fresh_creation(self):
        self.assertEqual(news.normalize("benzinga_rest", dict(direct(), updated=at(2)), at(3))["action"], "updated")
        for act in ("updated", "deleted"):
            self.assertEqual(news.normalize("benzinga_ws", socket_item(act), at(3))["action"], act)
        amended = socket_item()
        amended["data"]["content"]["updated"] = at(2)
        self.assertEqual(news.normalize("benzinga_ws", amended, at(3))["action"], "updated")

    def test_reject_identity_and_time_conflicts(self):
        conflict = socket_item()
        conflict["data"]["id"] = 99000002
        for source, item in (
            ("bend", direct()), ("benzinga_ws", conflict), ("benzinga_ws", socket_item("other")),
            ("benzinga_ws", {"kind": "ping"}), ("benzinga_rest", dict(direct(), id=True)),
            ("benzinga_rest", dict(direct(), created=at(1)[:-1])),
            ("benzinga_rest", dict(direct(), created=at(5))),
            ("benzinga_rest", dict(direct(), updated=at(0))),
            ("instnews", dict(wire(), title="\t")), ("instnews", dict(wire(), updated=at(3))),
            ("instnews", dict(wire(), source="other")), ("instnews", dict(wire(), fetched_at=at(0))),
            ("instnews", dict(wire(), fetched_at=at(5))),
        ):
            with self.subTest(source=source, item=item), self.assertRaises(ValueError):
                news.normalize(source, item, at(4))

    def test_no_redirects_or_ambiguous_publisher_numbers(self):
        link = wire()["link"]
        for bad in (link.replace("https", "http"), link.replace("www.", "fake."),
                    link.replace(".com", ".com@example.invalid"), link + "/99000003",
                    link.replace("/news", "/.."), "https://www.benzinga.com/image/20260302"):
            with self.subTest(link=bad), self.assertRaises(ValueError):
                news.normalize("instnews", dict(wire(), link=bad), at(4))


def response(rows, status=200):
    body = json.dumps({"items": rows, "count": len(rows)}).encode()
    item = MagicMock()
    item.__enter__.return_value = item
    item.status = status
    item.headers = Message()
    item.headers["Content-Type"] = "application/json"
    item.getheader.return_value = str(len(body))
    item.read.return_value = body
    return item


class ReaderTest(unittest.TestCase):
    def setUp(self):
        for name in ("HTTPSConnection", "validate_url", "_now"):
            p = patch.object(news, name)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)
        self.client = self.HTTPSConnection.return_value
        self._now.side_effect = [datetime(2032, 3, 2, 18, 20, s, tzinfo=timezone.utc)
                                 for s in (3, 7, 11, 15)]
        for name in ("monotonic", "sleep"):
            p = patch.object(news.time, name, return_value=2.0)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)

    def run_reader(self, *responses):
        self.client.getresponse.side_effect = responses
        return list(news.iter_instnews(polls=len(responses), allow_network=True))

    def test_no_network_without_exact_opt_in_and_safe_bounds(self):
        for params in ({}, {"allow_network": 1}, {"allow_network": True, "interval": 2.99},
                       {"allow_network": True, "interval": float("nan")},
                       {"allow_network": True, "polls": True}, {"allow_network": True, "polls": 1201}):
            with self.assertRaises(ValueError):
                list(news.iter_instnews(**dict({"polls": 2}, **params)))
        self.HTTPSConnection.assert_not_called()
        self.validate_url.assert_not_called()

    def test_advancing_cursor_and_repeated_anchor(self):
        first = wire()
        second = wire(44, 99000002, 4)
        rows = self.run_reader(response([first]), response([second, first]), response([second]))
        self.assertEqual([r["status"] for r in rows], ["BASELINE", "OK", "OK"])
        self.assertEqual(rows[0]["events"], [])
        self.assertEqual(rows[1]["events"], [dict(news.normalize("instnews", second, at(7)), action="observed")])
        self.assertEqual(rows[2]["events"], [])
        self.assertEqual(self.sleep.call_count, 2)
        self.sleep.assert_called_with(3.0)
        for call, suffix in zip(self.client.request.call_args_list, ["", "&after=39", "&after=43"]):
            self.assertEqual(call.args, ("GET", "/api/news?source=Benzinga_Wire&limit=50" + suffix))
            self.assertEqual(call.kwargs, {"headers": {"Accept": "application/json"}})
        self.HTTPSConnection.assert_called_with("www.instnews.net", timeout=6)
        self.assertEqual(self.client.close.call_count, 3)

    def test_skip_backlog_unsupported_and_repeat_ids(self):
        rows = self.run_reader(response([wire()]), response([
            wire(), wire(41, 99000002, 3), dict(wire(42), link="https://example.invalid"),
            wire(43, 99000001, 4), wire(44, 99000004, 4), wire(45, 99000004, 5)]))
        self.assertEqual(rows[1]["skipped"], {"BACKLOG": 1, "REPEATED_ARTICLE": 3, "UNSUPPORTED_ITEM": 1})
        self.assertEqual(rows[1]["events"], [])

    def test_throttle_terminates_and_cli_omits_transport_details(self):
        self.client.getresponse.side_effect = [response([wire()]), response([], 429)]
        output = io.StringIO()
        with patch.object(sys, "argv", ["test", "--polls", "4", "--allow-network"]), contextlib.redirect_stdout(output):
            self.assertEqual(news.main(), 1)
        events = [json.loads(v) for v in output.getvalue().splitlines()]
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["reason"], "THROTTLED")
        self.assertEqual(events[-1]["events"], [])
        self.assertEqual(self.client.close.call_count, 2)

    def test_http_error_redirect_truncation_size_duplicate_json_and_timeout(self):
        trunc, big, dup = [response([wire()]) for _ in range(3)]
        trunc.getheader.return_value = "2"
        big.getheader.return_value = str(news.MAX_BYTES + 1)
        dup.read.return_value = b'{"count":0,"count":1,"items":[]}'
        dup.getheader.return_value = None
        for problem in (response([], 302), trunc, big, dup, TimeoutError("untrusted error detail"), response([])):
            with self.subTest(problem=problem):
                result = self.run_reader(problem, response([wire()]))
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["status"], "GAP")
                self.assertNotIn("untrusted error detail", repr(result))
        big.read.assert_not_called()

    def test_overlap_integrity_and_rollover(self):
        for page in ([wire(42)], [wire(), wire()], [dict(wire(), title="Changed")],
                     [wire(i) for i in range(40, 90)], [wire(), wire(42, 99000003, 12)]):
            self._now.side_effect = [news._utc(at(3)), news._utc(at(7))]
            rows = self.run_reader(response([wire()]), response(page))
            self.assertEqual(rows[1]["status"], "GAP")
            self.assertEqual(rows[1]["events"], [])

    def test_disputed_overlap_blocks_the_whole_page(self):
        base, first, fresh = wire(), wire(44, 99000002, 4), wire(46, 99000003, 8)
        for marker in ({"action": "deleted"}, {"deleted": True}, {"updated": at(8)},
                       {"updated_at": at(8)}):
            with self.subTest(marker=marker):
                self._now.side_effect = [news._utc(at(i)) for i in (3, 7, 11)]
                rows = self.run_reader(response([base]), response([first, base]),
                                       response([fresh, dict(first, **marker)]))
                self.assertEqual([r["status"] for r in rows], ["BASELINE", "OK", "GAP"])
                self.assertEqual(rows[1]["events"][0]["article_id"], "99000002")
                self.assertEqual(rows[2]["reason"], "POSSIBLE_CORRECTION")
                self.assertEqual(rows[2]["events"], [])
                self.assertEqual(rows[2]["cursor"], 44)

    def test_changed_title_under_new_cursor_interrupts_reader(self):
        revised = dict(wire(41, 99000001, 4), title="Fictional firm withdraws outlook")
        rows = self.run_reader(response([wire()]), response([wire(), revised]))
        self.assertEqual(rows[1]["reason"], "POSSIBLE_CORRECTION")
        self.assertEqual(rows[1]["events"], [])

    def test_late_or_inverted_receipts_stop(self):
        for second in (2, 3, 10):
            self._now.side_effect = [news._utc(at(3)), news._utc(at(second))]
            rows = self.run_reader(response([wire()]), response([wire()]))
            self.assertEqual(rows[1]["reason"], "RECEIPT_GAP")


if __name__ == "__main__":
    unittest.main()
