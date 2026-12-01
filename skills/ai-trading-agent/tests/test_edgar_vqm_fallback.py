"""End-to-end SEC fallback tests retain frozen Yahoo data and unique issuer counting."""
import copy
from contextlib import redirect_stdout
import io
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from edgar_vqm import main, original, rank, write_new
from edgar_vqm_coverage import TickerIdentities, cashflow_evidence, completed_anchor, probe, provider_gaps
from public_research import digest, make_bundle

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_public_research import fixture


CUTOFF = '2026-06-10T20:00:00Z'
STARTS = ['2026-01-01', '2025-10-01', '2025-07-01', '2025-04-01']
ENDS = ['2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30']


def frozen():
    snapshot = fixture()
    snapshot['contract'] = {'decision_at': CUTOFF}
    return snapshot


def identity_data():
    return {'fields': ['cik','name','ticker','exchange'],
            'data': [[i+1, 'Issuer ' + str(i), 'DEMO' + str(i), 'Nasdaq'] for i in range(10)]}


def gap(row):
    row['cashflow'] = {'index': [], 'columns': [], 'data': []}
    row['errors'] = [{'component': 'cashflow', 'error': 'ValueError:EMPTY_PROVIDER_RESPONSE:cashflow'}]


def fake_facts():
    return {'fields': {'cashflow': {field: {end: {'period_start': start, 'period_end': end,
            'value': str(value), 'unit': 'USD', 'method':'REPORTED'} for start,end in zip(STARTS,ENDS)}
            for field,value in (('OperatingCashFlow', 15), ('CapitalExpenditure', -1))}}}


class Source:
    def read(self, cik, cutoff):
        return fake_facts()


class EdgarVqmTests(unittest.TestCase):
    def setUp(self):
        self.ids = TickerIdentities(identity_data(), '2026-05-01T12:00:00Z', CUTOFF)

    def test_unique_scores_and_peers_recomputed_and_source_failures_preserved(self):
        snapshot = frozen()
        gap(snapshot['rows'][9])
        del snapshot['rows'][9]['cashflow']  # Older snapshots can retain only the explicit provider error.
        extra = copy.deepcopy(snapshot['rows'][9])
        extra['symbol'] = 'DEMO9B'
        snapshot['rows'].append(extra)
        snapshot['universe_symbols'].append(extra['symbol'])
        # Shares of the same issuer, the native liquidity tie-break selects DEMO9.
        original_hash = digest(snapshot)
        result = rank(snapshot, self.ids, Source(), CUTOFF, 3)
        self.assertEqual(result['unique_issuers'], 10)
        self.assertEqual(result['universe_securities'], 11)
        self.assertEqual(result['baseline_scored_issuers'], 9)
        self.assertEqual(result['revised_scored_issuers'], 10)
        self.assertEqual(result['newly_scored_issuer_ids'], ['fictional:9'])
        self.assertEqual(result['newly_scored_by_reason'], {'EMPTY_STATEMENT_FILLED':1})
        self.assertEqual(result['source_audit'][1]['identity_issue'], 'NO_SEC_TICKER_MATCH')
        self.assertEqual(len(result['source_audit'][0]['cells_added']), 8)
        self.assertEqual(result['original_candidates'][0]['symbol'], 'DEMO8')
        self.assertEqual(result['revised_candidates'][0]['symbol'], 'DEMO9')
        self.assertEqual(digest(snapshot), original_hash)

    def test_peer_only_recovery_is_attributed_separately(self):
        snapshot = frozen()
        snapshot['rows'] = snapshot['rows'][:8]
        snapshot['universe_symbols'] = snapshot['universe_symbols'][:8]
        gap(snapshot['rows'][7])
        result = rank(snapshot, self.ids, Source(), CUTOFF, 3)
        self.assertEqual(result['baseline_scored_issuers'], 0)
        self.assertEqual(result['additional_scored_unique_issuers'], 8)
        self.assertEqual(result['newly_scored_by_reason'], {'EMPTY_STATEMENT_FILLED':1,'PEER_MINIMUM_AFTER_RERANK':7})

    def test_every_quarter_uses_the_same_income_and_cash_flow_span(self):
        snap = frozen()
        gap(snap['rows'][-1])
        for wrong in ('capex', 'both', 'income'):
            with self.subTest(wrong=wrong):
                source = Source()
                facts = fake_facts()
                oldest = ENDS[-1]
                if wrong in ('capex','both'):
                    facts['fields']['cashflow']['CapitalExpenditure'][oldest]['period_start'] = '2025-04-15'
                if wrong == 'both':
                    facts['fields']['cashflow']['OperatingCashFlow'][oldest]['period_start'] = '2025-04-15'
                    facts['statement_period_ends'] = ['2025-03-31']
                    self.assertFalse(cashflow_evidence(facts,date(2026,6,10))['recent_four_consecutive_cashflow_quarters'])
                if wrong == 'income':
                    facts['fields']['income'] = {'NetIncome':{oldest:dict(
                        facts['fields']['cashflow']['OperatingCashFlow'][oldest],period_start='2025-04-15')}}
                source.read = lambda cik, cutoff: facts
                self.assertEqual(rank(snap,self.ids,source,CUTOFF,3)['additional_scored_unique_issuers'],0)

    def test_newest_disclosed_period_cannot_be_skipped_when_both_cashflow_legs_conflict(self):
        from test_edgar_statement_facts import StatementFixture, CAPEX, OCF
        f = StatementFixture()
        latest = '2026-06-30'
        for start, end in zip(STARTS + ['2026-04-01'], ENDS + [latest]):
            acc = f.filing(end+'T19:00:00Z')
            for tag, value in ((OCF, 15), (CAPEX, 1)):
                f.fact(acc, tag, start, end, value)
                if end == latest:
                    f.fact(acc, tag, start, end, value + 3)
        facts = f.check()
        evidence = cashflow_evidence(facts, date(2026, 7, 1))
        self.assertEqual(evidence['periods'][latest], {'OperatingCashFlow': None, 'CapitalExpenditure': None})
        self.assertFalse(evidence['recent_four_consecutive_cashflow_quarters'])
        # The same newest period may not disappear from the comparison if the
        # surviving Yahoo income table ends one reporting period earlier.
        snap = frozen()
        snap['price_date'] = '2026-07-01'
        cutoff = snap['price_date'] + 'T20:00:00Z'
        snap['contract']['decision_at'] = cutoff
        snap['session_dates'] = [(date.fromisoformat(d) + timedelta(days=21)).isoformat() for d in snap['session_dates']]
        for row in snap['rows']:
            row['history']['index'] = snap['session_dates']
        gap(snap['rows'][-1])
        source = Source()
        source.read = lambda cik, cutoff: facts
        self.assertEqual(rank(snap,self.ids,source,cutoff,3)['additional_scored_unique_issuers'],0)

    def test_observed_values_and_other_failures_survive(self):
        snapshot = frozen()
        snapshot['rows'][1]['cashflow']['data'][0][0] = None
        gap(snapshot['rows'][2])
        snapshot['rows'][2]['info']['financialCurrency'] = 'JPY'
        gap(snapshot['rows'][3])
        snapshot['rows'][3]['industry'] = 'Banks - Regional'
        gap(snapshot['rows'][4])
        snapshot['rows'][4]['errors'][0]['error'] = 'TransportTimeout'
        result = rank(snapshot, self.ids, Source(), CUTOFF, 3)
        self.assertEqual(result['additional_scored_unique_issuers'], 0)
        result = rank(snapshot, self.ids, Source(), CUTOFF, 3, 'all-statement-gaps')
        row = next(r for r in result['source_audit'] if r['symbol']=='DEMO1')
        self.assertEqual(len(row['cells_added']), 1)
        self.assertEqual(row['cells_added'][0]['field'], 'OperatingCashFlow')
        self.assertEqual(result['newly_scored_by_reason'], {'OTHER_STATEMENT_CELLS_FILLED':2,'PEER_MINIMUM_AFTER_RERANK':6})
        self.assertFalse(result['full_universe_scored'])
        self.assertIn('INPUT:CURRENCY_NOT_USD', [x['reason'] for r in result['issuer_coverage'] for x in r['revised_exclusions']])

    def test_frozen_bundle_cutoff_count_and_identity_binding(self):
        data = frozen()
        bundle = make_bundle(data, 3)
        self.assertEqual(original(bundle, None)[1], bundle['result'])
        with self.assertRaisesRegex(ValueError, 'COUNT_MISMATCH'):
            original(bundle, 4)
        with self.assertRaisesRegex(ValueError, 'DECISION_CUTOFF'):
            rank(data, self.ids, Source(), '2026-06-11T20:00:00Z', 3)
        with self.assertRaisesRegex(ValueError, 'IDENTITY_AFTER'):
            TickerIdentities(identity_data(), '2026-06-10T20:00:01Z', CUTOFF)
        table = identity_data()
        table['data'].append([123, 'Another issuer', 'DEMO9', 'Nasdaq'])
        self.assertIsNone(TickerIdentities(table, CUTOFF,CUTOFF).resolve({'symbol':'DEMO9'})[0])
        self.assertIsNone(self.ids.resolve({'symbol':'DEMO9','listing_exchange_code':'N'})[0])
        bundle['result']['unique_issuers'] -= 1
        bundle['result_sha256'] = digest(bundle['result'])
        with self.assertRaisesRegex(ValueError, 'BASELINE_REPLAY'):
            original(bundle, None)

    def test_both_entry_points_require_a_completed_anchor(self):
        snapshot = frozen()
        for cutoff, reason in [('2026-04-10T20:00:00Z','ANCHOR_AFTER'), ('2026-06-10T13:30:00Z','ANCHOR_CLOSE_AFTER')]:
            with self.subTest(cutoff=cutoff):
                snapshot['contract']['decision_at'] = cutoff
                with self.assertRaisesRegex(ValueError,reason):
                    rank(snapshot,self.ids,Source(),cutoff,3)
                with self.assertRaisesRegex(ValueError,reason):
                    probe({'price_date': snapshot['price_date'],'fictional':True},self.ids,Source(),cutoff)
        snapshot['contract'].update(decision_at=CUTOFF, price_date='2026-06-09')
        with self.assertRaisesRegex(ValueError, 'PRICE_DATE_MISMATCH'):
            rank(snapshot,self.ids,Source(),CUTOFF,3)

    def test_real_exchange_session_uses_holiday_close(self):
        import importlib.util
        if importlib.util.find_spec('exchange_calendars') is None:
            self.skipTest('Real XNYS session lookup requires exchange_calendars')
        market = {'price_date':'2026-11-27'}
        self.assertEqual(str(completed_anchor(market,'2026-11-27T18:00:00Z')),market['price_date'])
        with self.assertRaisesRegex(ValueError,'ANCHOR_CLOSE_AFTER'):
            completed_anchor(market,'2026-11-27T17:59:59Z')
        with self.assertRaisesRegex(ValueError,'NOT_AN_XNYS_SESSION'):
            completed_anchor({'price_date':'2026-11-26'},'2026-11-27T18:00:00Z')

    def test_native_cli_and_probe_against_real_sec_zip_formats(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            data = frozen()
            gap(data['rows'][9])
            (root/'snapshot.json').write_text(json.dumps(data), encoding='utf-8')
            (root/'table.json').write_text(json.dumps(identity_data()), encoding='utf-8')
            name = 'CIK0000000010.json'
            acc = '0000000010-26-000001'
            company = {'cik':10, 'facts':{'us-gaap':{tag:{'units':{'USD':[
                {'start':s,'end':e,'form':'10-Q','filed':'2026-05-01','accn':acc,'val':v}
                for s,e in zip(STARTS,ENDS)]}} for tag,v in (
                    ('NetCashProvidedByUsedInOperatingActivities',15),('PaymentsToAcquireProductiveAssets',1))}}}
            submission = {'cik':'10','filings':{'recent':{'accessionNumber':[acc], 'form':['10-Q'],
                'filingDate':['2026-05-01'], 'acceptanceDateTime':['2026-05-01T13:00:00Z']}, 'files':[]}}
            for target, obj in (('facts.zip', company), ('subs.zip', submission)):
                with ZipFile(root/target, 'x') as pack:
                    pack.writestr(name, json.dumps(obj))
            def invoke(mode, source, extra=()):
                out = root/mode
                with redirect_stdout(io.StringIO()):
                    main([mode, str(root/source), str(root/'table.json'), str(root/'facts.zip'),
                          str(root/'subs.zip'), str(out),'--identity-as-of',CUTOFF,*extra])
                return json.loads((out/'report.json').read_bytes())
            self.assertEqual(invoke('rank','snapshot.json')['additional_scored_unique_issuers'],1)
            with self.assertRaisesRegex(ValueError, 'OUTPUT_MUST_BE_NEW'):
                invoke('rank','snapshot.json')
            errors = {'price_date':data['price_date'], 'fictional':True, 'universe_symbols':10, 'error_rows':[
                {'symbol':'DEMO9','errors':[str(data['rows'][9]['errors'][0])]}]}
            (root/'gaps.json').write_text(json.dumps(errors), encoding='utf-8')
            report = invoke('probe', 'gaps.json', ['--cutoff', CUTOFF])
            self.assertIsNone(report['additional_scored_unique_issuers'])
            self.assertEqual(report['ciks_with_four_recent_quarters_of_both_cashflow_fields'], 1)
            self.assertEqual(len(report['rows'][0]['source_members']['companyfacts']),1)
            errors['error_rows'].append(errors['error_rows'][0])
            with self.assertRaisesRegex(ValueError,'DUPLICATE'):
                provider_gaps(errors)
            bundle = make_bundle(data, 3)
            witness = root/'old-scorer.py'
            witness.write_bytes(b'raise ValueError("must not execute an input")\n')
            bundle['scorer_sha256'] = hashlib.sha256(witness.read_bytes()).hexdigest()
            self.assertEqual(original(bundle, None, witness)[1], bundle['result'])
            with self.assertRaisesRegex(ValueError, 'SCORER_VERSION'):
                original(bundle, None)
            with self.assertRaises(TypeError):
                write_new(root/'aborted', {'bad':object()})
            self.assertFalse((root/'aborted').exists())


if __name__ == '__main__':
    unittest.main()

