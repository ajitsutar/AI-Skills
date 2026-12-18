"""All examples are fictional, compressed in memory and independent of live data."""
from copy import deepcopy
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import historical_layers as layers


DAYS = ["2030-01-03", "2030-01-04", "2030-01-07"]
SOURCE = {"ref": "fictional/bars", "sha256": "a" * 64}
OTHER = {"ref": "fictional/control", "sha256": "b" * 64}
VINTAGE = "2030-01-07T22:00:00Z"
CUTOFF = "2030-01-09T00:00:00Z"
LATE = "2030-02-05T21:00:00Z"


def specification():
    episode = dict(security_id="s1", issuer_id="firm", share_class_id="class", episode="first",
                   symbol="NA", start_inclusive=DAYS[0], end_exclusive="2030-01-08",
                   reviewed=True, evidence=[SOURCE])
    return dict(schema_version=1, as_of=CUTOFF, calendar_reviewed=True, calendar_evidence=[SOURCE],
                sessions=[dict(date=d, close_at=d + "T21:00:00Z") for d in DAYS],
                episodes=[episode], layers=[])


def observations(role="observed", member="first.jsonl.gz"):
    return [dict(layer=member, role=role, security_id="s1", episode="first", symbol="NA", date=d,
                 available_at=d + "T21:01:00Z", level=100 + 10*i, transition_evidence=[SOURCE] if i else [],
                 transition_available_at=d + "T21:02:00Z" if i else None) for i, d in enumerate(DAYS)]


def add(contract, members, rows, role="observed", name="first.jsonl.gz", vintage=VINTAGE):
    body = "".join(json.dumps(r) + "\n" for r in rows).encode()
    members[name] = gzip.compress(body, mtime=0)
    contract["layers"].append(dict(
        name=name, role=role, provider="fiction", source=SOURCE, vintage_at=vintage,
        basis="distribution_adjusted", rows=len(rows), sha256=hashlib.sha256(members[name]).hexdigest(),
        anchor=DAYS[-1] if role == "experimental" else None))


def load(rows):
    contract, members = specification(), {}
    add(contract, members, rows)
    return layers.load_layers(contract, members)["layers"]["observed"]


class LayersTest(unittest.TestCase):
    def test_role_separation_and_explicit_experiment(self):
        contract, members = specification(), {}
        for role in ("observed", "later_observation", "experimental"):
            name = role + ".jsonl.gz"
            add(contract, members, observations(role, name), role, name, VINTAGE if role == "observed" else LATE)
        result = layers.load_layers(contract, members)
        self.assertEqual(result["omitted_estimates"], 3)
        self.assertEqual(result["layers"]["experimental"], [])
        self.assertEqual(len(result["layers"]["later_observation"]), 3)
        self.assertFalse(result["point_in_time_certified"])
        opt = layers.load_layers(contract, members, experimental=True)
        self.assertEqual(opt["layers"]["observed"], result["layers"]["observed"])
        self.assertEqual(len(opt["layers"]["experimental"]), 3)
        with self.assertRaises(ValueError):
            layers.load_layers(contract, members, experimental=1)

    def test_transition_knows_both_legs_and_review(self):
        rows = observations()
        rows[0]["available_at"] = "2030-01-08T12:00:00Z"
        rows[2]["transition_available_at"] = "2030-01-08T20:00:00Z"
        output = load(rows)
        self.assertEqual(output[1]["change_available_at"], "2030-01-08T12:00:00+00:00")
        self.assertEqual(output[2]["change_available_at"], "2030-01-08T20:00:00+00:00")
        self.assertAlmostEqual(output[1]["change_fraction"], 0.1)
        self.assertAlmostEqual(output[2]["change_fraction"], 120/110 - 1)

    def test_gaps_and_unverified_edges(self):
        rows = observations()
        self.assertEqual(load(rows[::2])[-1]["blocked"], "NONCONSECUTIVE")
        rows[1].update(transition_evidence=[], transition_available_at=None)
        self.assertIsNone(load(rows)[1]["change_fraction"])
        self.assertIsNone(load(rows)[1]["change_available_at"])

    def test_no_splice_between_files(self):
        contract, members = specification(), {}
        add(contract, members, observations()[:2])
        name = "patch.jsonl.gz"
        add(contract, members, observations(member=name)[2:], name=name)
        self.assertEqual(layers.load_layers(contract, members)["layers"]["observed"][-1]["blocked"], "SEGMENT_START")
        contract["layers"].pop()
        add(contract, members, observations(member=name)[1:], name=name)
        with self.assertRaises(ValueError):
            layers.load_layers(contract, members)

    def test_mismatches_rejected_even_with_fresh_hash(self):
        for patch in (dict(role="later_observation"), dict(role=""), dict(symbol="XX"),
                      dict(available_at=LATE), dict(available_at="2030-01-04T14:00:00Z"),
                      dict(available_at=VINTAGE[:-1]), dict(episode="second"), dict(security_id="s2"),
                      dict(transition_available_at=LATE), dict(level=True), dict(level=0),
                      dict(level=float("inf")), dict(date=DAYS[0])):
            rows = observations()
            rows[1].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                load(rows)
        rows = observations()
        del rows[0]["role"]
        with self.assertRaises(ValueError):
            load(rows)

    def test_role_sensitive_identity_calendar_and_provenance(self):
        contract, members = specification(), {}
        add(contract, members, observations())
        for update in (dict(vintage_at=LATE), dict(source={}), dict(basis="close"),
                       dict(role="approximate"), dict(rows=2), dict(sha256="0" * 64)):
            broken = deepcopy(contract)
            broken["layers"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                layers.load_layers(broken, members)
        for change in (dict(calendar_reviewed=False), dict(calendar_evidence=[])):
            with self.assertRaises(ValueError):
                layers.load_layers(dict(contract, **change), members)
        with self.assertRaises(ValueError):
            layers.load_layers(contract, dict(members, extra=b""))
        for update in (dict(security_id="s2", issuer_id="other"),
                       dict(issuer_id="other", symbol="ZZ", start_inclusive="2030-01-08",
                            end_exclusive="2030-01-09")):
            broken = deepcopy(contract)
            broken["episodes"].append(dict(contract["episodes"][0], episode="other", **update))
            with self.assertRaises(ValueError):
                layers.load_layers(broken, members)

    def test_copy_is_checked_byte_for_byte(self):
        data = b"fictional"
        args = len(data), hashlib.sha256(data).hexdigest()
        result = layers.verify_copy(BytesIO(data), BytesIO(data), *args)
        self.assertFalse(result["cleanup_authorized"])
        for broken in (data[:-1], b"x" + data[1:], data + b"x"):
            with self.assertRaises(ValueError):
                layers.verify_copy(BytesIO(data), BytesIO(broken), *args)


def panel():
    bars = [dict(date=d, open=c, low=c-1, high=c+1, close=c, volume=v)
            for d, c, v in zip(DAYS, (100, 99, 49.5), (100, 200, 300))]
    return dict(bars=bars, basis="raw", vintage_at=VINTAGE, provider="original",
                role="observed", security_id="s1", episode="first", source=SOURCE)


def actions():
    return [dict(date=d, security_id="s1", episode="first", cash=c, split=s, evidence=[SOURCE])
            for d, c, s in zip(DAYS[1:], (1, 0), (1, 2))]


def control():
    return dict(panel(), basis="distribution_adjusted", source=OTHER, provider="comparison",
                bars=[dict(date=d, level=81) for d in DAYS])


class DiagnosticsTest(unittest.TestCase):
    def test_overlap_scale_and_volume(self):
        original = panel()
        target = dict(panel(), provider="comparison", source=OTHER)
        for row in target["bars"]:
            for k in ("open", "high", "low", "close"):
                row[k] *= 2
        args = dict(price_tolerance=0, volume_tolerance=0, min_dates=3, scale=2)
        self.assertTrue(layers.check_overlap(original, target, **args)["within_tolerance"])
        target["bars"][0]["volume"] += 2
        result = layers.check_overlap(original, target, **args)
        self.assertEqual(result["discrepancies"], [dict(date=DAYS[0], field="volume", relative_error=abs(100/102-1))])
        with self.assertRaises(ValueError):
            layers.check_overlap(original, original, **args)
        original["bars"][1]["low"] = 400
        with self.assertRaises(ValueError):
            layers.check_overlap(original, target, **args)

    def test_split_distribution_control_and_disagreement(self):
        result = layers.reconstruct(panel(), DAYS, actions(), control=control())
        self.assertEqual(result["levels"], {d: 49.5 for d in DAYS})
        self.assertEqual(result["comparison"], "WITHIN_TOLERANCE")
        self.assertEqual(result["role"], "experimental")
        bad = control()
        bad["bars"][0]["level"] += 2
        self.assertEqual(layers.reconstruct(panel(), DAYS, actions(), control=bad)["comparison"], "DISAGREEMENT")
        self.assertEqual(layers.reconstruct(panel(), DAYS, actions(), control=dict(control(), bars=control()["bars"][1:]))["comparison"], "PARTIAL")
        result = layers.reconstruct(panel(), DAYS, actions())
        self.assertEqual(result["comparison"], "UNTESTED")
        self.assertIsNone(result["max_error"])

    def test_unsupported_runs_and_self_comparison(self):
        for patch in (dict(cash=3), dict(split=1), dict(evidence=[]), dict(date=DAYS[1]), dict(episode="different")):
            ledger = actions()
            ledger[1].update(patch)
            with self.assertRaises(ValueError):
                layers.reconstruct(panel(), DAYS, ledger)
        with self.assertRaises(ValueError):
            layers.reconstruct(panel(), DAYS[::2], actions())
        with self.assertRaises(ValueError):
            layers.reconstruct(panel(), DAYS, actions(), control=dict(control(), source=SOURCE))


if __name__ == "__main__":
    unittest.main()
