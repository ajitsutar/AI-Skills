import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


SCRIPT = Path(__file__).resolve().with_name("deal_memory.py")
SPEC = importlib.util.spec_from_file_location("deal_memory_under_test", SCRIPT)
deal_memory = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = deal_memory
assert SPEC.loader is not None
SPEC.loader.exec_module(deal_memory)


def deal(price=100, currency="USD", url="https://shop.example/item?id=1&utm_source=test", **updates):
    value = {
        "store": "Example Shop",
        "product_url": url,
        "item_id": "widget-1",
        "model": "Widget",
        "variant": {"color": "Blue", "size": "Large"},
        "condition": "New",
        "seller": "Example Seller",
        "price": price,
        "currency": currency,
    }
    value.update(updates)
    return value


class DealKeyTests(unittest.TestCase):
    def test_help_lists_claim_protocol(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("claim", result.stdout)
        self.assertIn("commit", result.stdout)

    def test_tracking_parameters_and_query_order_are_canonical(self):
        first = deal(url="https://SHOP.example:443/item?b=2&utm_source=x&a=1#fragment")
        second = deal(url="https://shop.example/item?a=1&b=2&utm_source=y")
        self.assertEqual(deal_memory.build_offer_key(first), deal_memory.build_offer_key(second))

    def test_currency_is_part_of_identity(self):
        self.assertNotEqual(
            deal_memory.build_offer_key(deal(currency="USD")),
            deal_memory.build_offer_key(deal(currency="CAD")),
        )

    def test_empty_identity_and_missing_currency_are_rejected(self):
        with self.assertRaises(ValueError):
            deal_memory.build_key({})
        with self.assertRaisesRegex(ValueError, "currency"):
            deal_memory.build_key({"product_id": "one", "price": 10})

    def test_config_booleans_are_strict(self):
        with self.assertRaisesRegex(ValueError, "true or false"):
            deal_memory.policy_from_config({"memory": {"treat_lower_price_as_new": "false"}})

    def test_key_policy_must_populate_non_currency_identity(self):
        policy = deal_memory.policy_from_config({"memory": {"key_fields": ["currency"]}})
        with self.assertRaisesRegex(ValueError, "non-currency"):
            deal_memory.build_offer_key(deal(), policy)

    def test_configured_shipping_field_changes_offer_key(self):
        policy = deal_memory.policy_from_config(
            {
                "memory": {
                    "key_fields": ["store", "product_id_or_url", "shipping"],
                    "treat_lower_price_as_new": True,
                }
            }
        )
        self.assertNotEqual(
            deal_memory.build_offer_key(deal(shipping="free"), policy),
            deal_memory.build_offer_key(deal(shipping="$9.99"), policy),
        )

    def test_required_key_fields_fail_closed_when_evidence_is_missing(self):
        policy = deal_memory.policy_from_config(
            {
                "memory": {
                    "key_fields": ["store", "product_id_or_url", "seller", "currency"],
                    "required_key_fields": ["store", "product_id_or_url", "seller"],
                }
            }
        )
        with self.assertRaisesRegex(ValueError, "seller"):
            deal_memory.build_key(deal(seller=""), policy)

    def test_required_key_fields_must_be_identity_fields(self):
        with self.assertRaisesRegex(ValueError, "not present"):
            deal_memory.policy_from_config(
                {"memory": {"key_fields": ["store", "currency"], "required_key_fields": ["seller"]}}
            )


class FrontpageTests(unittest.TestCase):
    def setUp(self):
        self.policy = deal_memory.policy_from_config({"mode": "hottest"})
        self.candidate = {
            "deal_kind": "frontpage", "store": "Example Shop", "title": "Blue Widget",
            "final_url": "https://SHOP.example:443/Widget?b=2&utm_source=x&a=1#details",
            "price": "100.00", "currency": "USD",
        }
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.memory = Path(scratch.name) / "memory.json"

    def test_legacy_key_and_pending_claim_compatibility(self):
        # Values captured before frontpage keys existed.
        key = "deal:v2:9a18e3cb5f65dbc63d5cf8389cc061700c3a289ec746b7eb373ff8c375dda9f7"
        offer = "offer:v2:cab79bc9672544d17f0440cc2ec7299e2ed50b18a5a5f61a717ed11e14de92e2"
        for policy in (None, self.policy):
            self.assertEqual(deal_memory.build_key(deal(), policy), key)
            self.assertEqual(deal_memory.build_offer_key(deal(), policy), offer)
        self.memory.write_text(json.dumps({"pending_claims": [{
            "deal_key": key, "offer_key": offer, "claim_id": "old-claim",
            "claimed_at": "2000-01-01T00:00:00Z", "expires_at": "2000-01-01T01:00:00Z",
        }]}), encoding="utf-8")
        self.assertEqual(deal_memory.claim_deal(self.memory, deal(), self.policy)["status"], "already_claimed")
        record = deal_memory.commit_claim(self.memory, "old-claim", deal(), None, None, self.policy)
        self.assertNotIn("deal_kind", record)
        self.assertEqual((record["deal_key"], record["offer_key"]), (key, offer))

    def test_fixed_identity_and_custom_targeted_policy(self):
        policy = deal_memory.policy_from_config({"mode": "hottest", "memory": {
            "key_fields": ["store", "product_id_or_url", "shipping"], "required_key_fields": ["shipping"],
        }})
        key = deal_memory.build_key(self.candidate, self.policy)
        self.assertEqual(deal_memory.build_key(dict(self.candidate, shipping="overnight", sku="ABC"), policy), key)
        targeted = dict(deal(), title="Blue Widget", final_url=self.candidate["final_url"])
        with self.assertRaisesRegex(ValueError, "shipping"):
            deal_memory.build_key(targeted, policy)
        targeted["shipping"] = "Free"
        self.assertEqual(deal_memory.build_key(targeted, policy),
                         "deal:v2:4de46a8450064d9cc93481184e59fd8fac7fc80b03286130db69a5628443d0c7")

    def test_url_and_text_canonicalization(self):
        candidate = self.candidate
        same = dict(candidate, final_url="https://shop.example/Widget?a=1&b=2", currency=" usd ",
                    store="EXAMPLE   SHOP", title=" Blue  WIDGET ", price=100)
        key = deal_memory.build_key(candidate, self.policy)
        self.assertEqual(deal_memory.build_key(same, self.policy), key)
        for changes in ({"title": "Another widget"}, {"store": "Other store"}, {"currency": "CAD"},
                        {"final_url": same["final_url"].replace("Widget", "widget")},
                        {"final_url": same["final_url"].replace("b=2", "b=3")}):
            with self.subTest(changes=changes):
                self.assertNotEqual(deal_memory.build_key(dict(same, **changes), self.policy), key)
        keep_tracking = deal_memory.policy_from_config({"mode": "hottest", "memory": {
            "strip_tracking_parameters": False,
        }})
        self.assertNotEqual(deal_memory.build_key(candidate, keep_tracking), deal_memory.build_key(same, keep_tracking))
        self.assertEqual(deal_memory.build_key(dict(same, price=0), self.policy),
                         deal_memory.build_key(dict(same, price="-0.00"), self.policy))

    def test_malformed_candidates_cannot_claim(self):
        for mode in (None, "targeted", "Hottest"):
            with self.assertRaisesRegex(ValueError, "mode hottest"):
                deal_memory.claim_deal(self.memory, self.candidate, deal_memory.policy_from_config({"mode": mode}))
        policy = deal_memory.policy_from_config({"mode": "hottest", "memory": {"treat_lower_price_as_new": False}})
        for name, invalid in {
            "store": [None, False, "   "], "title": ["", {}, []], "currency": ["", "US", "123", 123],
            "final_url": [None, "not-a-url", "//shop.example/x", "ftp://example/x", "https://user:pw@shop/x",
                          "https://shop:bad/x", "https://shop.exa mple/x", "https://shop.example\\other/x"],
            "price": [None, True, "NaN", "Infinity", -1, {}],
        }.items():
            for value in invalid:
                with self.subTest(field=name, value=value), self.assertRaises(ValueError):
                    deal_memory.claim_deal(self.memory, dict(self.candidate, **{name: value}), policy)
        self.assertFalse(self.memory.exists())

    def test_claim_commit_and_best_prior_price(self):
        candidate, policy = self.candidate, self.policy
        lower = dict(candidate, price=80)
        claim = deal_memory.claim_deal(self.memory, candidate, policy)
        self.assertEqual(claim["status"], "claimed")
        self.assertEqual(deal_memory.claim_deal(self.memory, lower, policy)["status"], "already_claimed")
        with self.assertRaisesRegex(ValueError, "does not match"):
            deal_memory.commit_claim(self.memory, claim["claim_id"], lower, None, None, policy)
        record = deal_memory.commit_claim(self.memory, claim["claim_id"], candidate, None, None, policy)
        for name in ("deal_kind", "title", "final_url"):
            self.assertEqual(record[name], candidate[name])
        self.assertEqual(deal_memory.build_offer_key(record, policy), claim["offer_key"])
        self.assertEqual(deal_memory.claim_deal(self.memory, candidate, policy)["reason"], "exact_deal_key")
        second = deal_memory.claim_deal(self.memory, lower, policy)
        self.assertEqual(second["reason"], "lower_price")
        deal_memory.commit_claim(self.memory, second["claim_id"], lower, None, None, policy)
        rebound = deal_memory.claim_deal(self.memory, dict(candidate, price=90), policy)
        self.assertEqual((rebound["status"], rebound["best_prior_price"]), ("duplicate", "80"))
        self.assertEqual(deal_memory.read_memory(self.memory)["pending_claims"], [])

    def test_repeat_suppression_still_binds_claim_to_actual_price(self):
        policy = deal_memory.policy_from_config({"mode": "hottest", "memory": {"treat_lower_price_as_new": False}})
        lower = dict(self.candidate, price=1)
        self.assertEqual(deal_memory.build_key(self.candidate, policy), deal_memory.build_key(lower, policy))
        claim = deal_memory.claim_deal(self.memory, self.candidate, policy)
        with self.assertRaisesRegex(ValueError, "does not match"):
            deal_memory.commit_claim(self.memory, claim["claim_id"], lower, None, None, policy)
        deal_memory.commit_claim(self.memory, claim["claim_id"], self.candidate, None, None, policy)
        self.assertEqual(deal_memory.claim_deal(self.memory, lower, policy)["status"], "duplicate")

    def test_mixed_history_keeps_targeted_and_frontpage_claims_independent(self):
        policy = deal_memory.policy_from_config({"mode": "hottest", "memory": {
            "key_fields": ["store", "final_url", "title", "currency"],
        }})
        targeted = {k: v for k, v in self.candidate.items() if k != "deal_kind"}
        self.assertNotEqual(deal_memory.build_offer_key(targeted, policy),
                            deal_memory.build_offer_key(self.candidate, policy))
        first = deal_memory.claim_deal(self.memory, targeted, policy)
        second = deal_memory.claim_deal(self.memory, self.candidate, policy)
        self.assertEqual((first["status"], second["status"]), ("claimed", "claimed"))
        with self.assertRaisesRegex(ValueError, "does not match"):
            deal_memory.commit_claim(self.memory, first["claim_id"], self.candidate, None, None, policy)
        for claim, candidate in ((second, self.candidate), (first, targeted)):
            deal_memory.commit_claim(self.memory, claim["claim_id"], candidate, None, None, policy)
            self.assertTrue(deal_memory.check_deal(self.memory, candidate, policy)["duplicate"])
        self.assertEqual(len(deal_memory.read_memory(self.memory)["alerts_sent"]), 2)

    def test_invalid_prior_price_does_not_authorize_a_lower_price_alert(self):
        record = deal_memory.record_alert(self.memory, self.candidate, None, None, self.policy)
        memory = {"alerts_sent": [dict(record, price="unknown")]}
        with self.assertRaisesRegex(ValueError, "manual review"):
            deal_memory.classify_deal(memory, dict(self.candidate, price=80), self.policy)


class DealMemoryTests(unittest.TestCase):
    def test_only_lower_price_is_new_by_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            deal_memory.record_alert(memory, deal(price=100), None, None)
            self.assertTrue(deal_memory.check_deal(memory, deal(price=110))["duplicate"])
            lower = deal_memory.check_deal(memory, deal(price=90))
            self.assertFalse(lower["duplicate"])
            self.assertEqual(lower["reason"], "lower_price")

    def test_policy_can_suppress_all_repeat_offer_prices(self):
        policy = deal_memory.policy_from_config(
            {"memory": {"key_fields": list(deal_memory.DEFAULT_IDENTITY_FIELDS), "treat_lower_price_as_new": False}}
        )
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            deal_memory.record_alert(memory, deal(price=100), None, None, policy)
            result = deal_memory.check_deal(memory, deal(price=80), policy)
            self.assertTrue(result["duplicate"])
            self.assertIn(result["reason"], {"exact_deal_key", "offer_already_alerted"})

    def test_concurrent_claims_allow_only_one_sender(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda _: deal_memory.claim_deal(memory, deal(), lease_seconds=60), range(2)))
            statuses = sorted(result["status"] for result in results)
            self.assertEqual(statuses, ["already_claimed", "claimed"])
            stored = json.loads(memory.read_text(encoding="utf-8"))
            self.assertEqual(len(stored["pending_claims"]), 1)

    def test_subprocess_claims_allow_only_one_sender(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            payload = json.dumps(deal())
            command = [
                sys.executable,
                "-B",
                str(SCRIPT),
                "claim",
                "--memory",
                str(memory),
                "--deal",
                payload,
                "--lease-seconds",
                "60",
            ]
            processes = [
                subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for _ in range(2)
            ]
            completed = [process.communicate(timeout=15) for process in processes]
            for process, (_, stderr) in zip(processes, completed):
                self.assertEqual(process.returncode, 0, stderr)
            statuses = sorted(json.loads(stdout)["status"] for stdout, _ in completed)
            self.assertEqual(statuses, ["already_claimed", "claimed"])

    def test_expired_claim_stays_blocking_until_explicit_release(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            deal_memory.claim_deal(memory, deal(), lease_seconds=60)
            stored = json.loads(memory.read_text(encoding="utf-8"))
            stored["pending_claims"][0]["claimed_at"] = "2000-01-01T00:00:00+00:00"
            stored["pending_claims"][0]["expires_at"] = "2000-01-01T00:01:00+00:00"
            memory.write_text(json.dumps(stored), encoding="utf-8")

            result = deal_memory.claim_deal(memory, deal(), lease_seconds=60)
            self.assertEqual(result["status"], "already_claimed")
            self.assertTrue(result["claim_expired"])
            self.assertIn("remains blocking", result["claim_warning"])

    def test_malformed_claim_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            memory.write_text(
                json.dumps({"alerts_sent": [], "pending_claims": [{"claim_id": "ambiguous"}]}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "manual review"):
                deal_memory.claim_deal(memory, deal(), lease_seconds=60)

    def test_future_memory_version_and_malformed_alert_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            memory.write_text(json.dumps({"version": deal_memory.KEY_VERSION + 1}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "newer than supported"):
                deal_memory.read_memory(memory)

            memory.write_text(json.dumps({"alerts_sent": [{"price": "100"}]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "deal_key"):
                deal_memory.read_memory(memory)

    def test_utf8_bom_memory_is_accepted(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            memory.write_bytes(b"\xef\xbb\xbf" + json.dumps({"alerts_sent": [], "pending_claims": []}).encode("utf-8"))

            loaded = deal_memory.read_memory(memory)

            self.assertEqual(loaded["alerts_sent"], [])
            self.assertEqual(loaded["pending_claims"], [])

    def test_plausible_legacy_alert_blocks_notification_until_migrated(self):
        legacy = deal(price=100)
        legacy.pop("currency")
        legacy["deal_key"] = "example:widget-1|Widget|Blue|Large|100"
        memory = {"alerts_sent": [legacy], "pending_claims": []}

        result = deal_memory.classify_deal(memory, deal(price=90))

        self.assertTrue(result["duplicate"])
        self.assertEqual(result["reason"], "legacy_record_requires_migration")
        self.assertEqual(result["legacy_deal_keys"], [legacy["deal_key"]])
        self.assertIn("blocked", result["warning"])

    def test_materially_different_legacy_offer_is_not_blocked(self):
        legacy = deal(price=100)
        legacy.pop("currency")
        legacy["deal_key"] = "example:widget-1|Widget|Blue|Large|100"
        memory = {"alerts_sent": [legacy], "pending_claims": []}

        result = deal_memory.classify_deal(memory, deal(seller="Another Seller"))

        self.assertFalse(result["duplicate"])
        self.assertEqual(result["reason"], "new_offer")

    def test_memory_path_is_canonicalized_before_locking(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "nested").mkdir()
            direct = root / "memory.json"
            alias = root / "nested" / ".." / "memory.json"
            self.assertEqual(
                deal_memory.canonical_memory_path(direct),
                deal_memory.canonical_memory_path(alias),
            )

    def test_commit_records_delivery_and_removes_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            claimed = deal_memory.claim_deal(memory, deal(), lease_seconds=60)
            record = deal_memory.commit_claim(memory, claimed["claim_id"], deal(), None, "sent")
            self.assertEqual(record["notes"], "sent")
            self.assertTrue(deal_memory.check_deal(memory, deal())["duplicate"])
            stored = json.loads(memory.read_text(encoding="utf-8"))
            self.assertEqual(stored["pending_claims"], [])
            self.assertEqual(len(stored["alerts_sent"]), 1)

    def test_release_allows_retry_after_failed_notification(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            claimed = deal_memory.claim_deal(memory, deal(), lease_seconds=60)
            with self.assertRaisesRegex(ValueError, "explicit confirmation"):
                deal_memory.release_claim(memory, claimed["claim_id"])
            self.assertTrue(
                deal_memory.release_claim(
                    memory,
                    claimed["claim_id"],
                    confirmed_no_delivery=True,
                    reason="Provider returned a definitive rejection before acceptance.",
                )
            )
            retried = deal_memory.claim_deal(memory, deal(), lease_seconds=60)
            self.assertEqual(retried["status"], "claimed")
            stored = json.loads(memory.read_text(encoding="utf-8"))
            self.assertEqual(len(stored["claim_releases"]), 1)
            self.assertEqual(stored["claim_releases"][0]["claim_id"], claimed["claim_id"])
            self.assertIn("definitive rejection", stored["claim_releases"][0]["reason"])

    def test_concurrent_records_are_not_lost_or_corrupted(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = Path(temporary) / "memory.json"
            candidates = [
                deal(url="https://shop.example/item/one", item_id="one", model="One"),
                deal(url="https://shop.example/item/two", item_id="two", model="Two"),
            ]
            with ThreadPoolExecutor(max_workers=2) as executor:
                list(executor.map(lambda candidate: deal_memory.record_alert(memory, candidate, None, None), candidates))
            stored = json.loads(memory.read_text(encoding="utf-8"))
            self.assertEqual(len(stored["alerts_sent"]), 2)


if __name__ == "__main__":
    unittest.main()
