import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from execution_handoff import handoff
from nasdaq_night_orders import CHECKS
from paper_exchange import replay


QUOTE = '2026-12-07T03:54:36-05:00'
ORDER = '2026-12-07T03:54:38-05:00'
FILL = '2026-12-07T03:54:40-05:00'
CLOSE = '2026-12-07T03:55:00-05:00'


def order():
    return dict(symbol='TEST', side='buy', quantity='10', order_type='limit',
                limit_price='10.00', time_in_force='SDAY')


def context(when):
    checks = {k: dict(status='SUPPORTED', basis='fictional venue/broker fixture') for k in CHECKS}
    checks['order_terms']['terms'] = dict(venue='XNAS', asset_class='equity', **order())
    return dict(at=when, venue='XNAS', instrument='TEST', asset_class='equity',
                evidence_mode='hypothetical', time_in_force='SDAY',
                checks=checks)


def packet():
    quote = dict(type='quote', id='quote', at=QUOTE, instrument='TEST', bid='9.90', ask='10',
                 bid_size=10, ask_size=10, venue='XNAS', feed_coverage=dict(kind='night', source='fixture'))
    entry = order()
    entry['instrument'] = entry.pop('symbol')
    entry.update(type='order', id='entry', at=ORDER, order_id='one', night_evidence=context(ORDER))
    fill = dict(type='fill', id='trade', at=FILL, order_id='one', quantity='3', price='10',
                fee='0', settle_at=FILL, night_evidence=context(FILL))
    return dict(schema_version=1, environment='paper', base_currency='USD', initial_cash={'USD':200},
                instruments=[dict(id='TEST', kind='equity', currency='USD', multiplier=1,
                                  quantity_step=1, price_tick='0.01')],
                session_profile='nasdaq_23_5', events=[quote, entry, fill], as_of=CLOSE,
                max_quote_age_seconds=60, max_fx_age_seconds=60)


class NasdaqNightOrders(unittest.TestCase):
    def test_normal_handoff_and_cli(self):
        payload, snapshot = order(), context(ORDER)
        original = copy.deepcopy(payload)
        observed = handoff({'arguments': payload}, xnas_night=snapshot)
        self.assertEqual(observed['xnas_night_assessment']['status'], 'HYPOTHETICAL_ONLY')
        self.assertFalse(observed['skill_submitted_order'])
        self.assertEqual(payload, original)
        self.assertNotIn('xnas_night_assessment', handoff(payload))
        snapshot['evidence_mode'] = 'observed'
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp).resolve() / 'snapshot.json'
            profile.write_text(json.dumps(snapshot), encoding='utf-8')
            proc = subprocess.run([sys.executable, '-B', str(SCRIPTS/'execution_handoff.py'),
                                   '--xnas-night', str(profile)], input=json.dumps(payload), text=True,
                                  capture_output=True, check=True)
            duplicate = subprocess.run(proc.args, input='{"order_type":"market","order_type":"limit"}',
                                       text=True, capture_output=True)
            self.assertNotEqual(duplicate.returncode, 0)
            self.assertIn('unique string keys', duplicate.stderr)
        checked = json.loads(proc.stdout)['xnas_night_assessment']
        self.assertEqual(checked['status'], 'SUPPORTED_BY_SUPPLIED_EVIDENCE')
        self.assertEqual(checked['schedule']['live_status'], 'unverified')
        self.assertEqual(checked['schedule']['close'], CLOSE)
        self.assertFalse(checked['reentry_planned'])

    def test_schedule_does_not_establish_tradability(self):
        for dimension in CHECKS:
            with self.subTest(dimension=dimension):
                snapshot = context(ORDER)
                snapshot['checks'].pop(dimension)
                assessment = handoff(order(), xnas_night=snapshot)['xnas_night_assessment']
                self.assertIn(dimension, assessment['unknown'])
                self.assertEqual(assessment['status'], 'UNKNOWN')
                snapshot['checks'][dimension] = dict(status='UNSUPPORTED', basis='fictional negative')
                assessment = handoff(order(), xnas_night=snapshot)['xnas_night_assessment']
                self.assertEqual(assessment['status'], 'UNSUPPORTED')

    def test_session_terms_and_symbol_routing(self):
        for changes, evidence, expected in [
                ({'order_type':'market'}, {}, 'UNSUPPORTED'), ({'peg':'midpoint'}, {}, 'UNSUPPORTED'),
                ({'quantity':'0.5'}, {}, 'UNSUPPORTED'), ({'symbol':'OTHER'}, {}, 'UNSUPPORTED'),
                ({'quantity':'1000000'}, {}, 'UNSUPPORTED'), ({'limit_price':'200000.00'}, {}, 'UNSUPPORTED'),
                ({}, {'at':CLOSE}, 'UNSUPPORTED'), ({}, {'asset_class':'option'}, 'UNSUPPORTED'),
                ({}, {'venue':'OTHER'}, 'UNSUPPORTED'), ({'order_type':None}, {}, 'UNKNOWN'),
                ({'time_in_force':'ON_CLOSE'}, {'time_in_force':'ON_CLOSE'}, 'UNSUPPORTED'),
                ({'time_in_force':'DAY'}, {'time_in_force':'DAY'}, 'UNKNOWN'),
                ({'time_in_force':'IOC'}, {'time_in_force':'IOC'}, 'HYPOTHETICAL_ONLY')]:
            with self.subTest(changes=changes, evidence=evidence):
                snapshot = context(ORDER) | evidence
                if 'time_in_force' in evidence:
                    snapshot['checks']['order_terms']['terms']['time_in_force'] = evidence['time_in_force']
                report = handoff(order() | changes, xnas_night=snapshot)
                self.assertEqual(report['xnas_night_assessment']['status'], expected)
                self.assertEqual(report['payload'], order() | changes)

    def test_order_terms_source_applies_to_only_its_observed_order(self):
        for mode in ('observed', 'hypothetical'):
            snapshot = context(ORDER) | {'instrument':'TSTB', 'evidence_mode': mode}
            observed = order() | {'symbol':'TSTB', 'quantity':'13', 'limit_price':'43.62'}
            fact = snapshot['checks']['order_terms']
            fact['terms'] = dict(venue='XNAS', asset_class='equity', **observed)
            eligible = 'HYPOTHETICAL_ONLY' if mode == 'hypothetical' else 'SUPPORTED_BY_SUPPLIED_EVIDENCE'
            exact = observed | {'quantity':13, 'limit_price':'43.620'}
            self.assertEqual(handoff(exact, xnas_night=snapshot)['xnas_night_assessment']['status'], eligible)
            substitute = observed | {'side':'sell', 'quantity':'180', 'limit_price':'42.10'}
            wrong = handoff(substitute, xnas_night=snapshot)['xnas_night_assessment']
            self.assertEqual(wrong['status'], 'UNSUPPORTED')
            self.assertEqual(set(wrong['unsupported']), {'order_terms_side','order_terms_quantity','order_terms_limit_price'})
            for field, different in dict(venue='XASE', asset_class='etf', symbol='OTHER', side='sell',
                                         quantity='81', order_type='market', limit_price='43.620000000000001',
                                         time_in_force='IOC').items():
                saved = fact['terms'].pop(field)
                with self.subTest(mode=mode, omitted=field):
                    missing = handoff(exact, xnas_night=snapshot)['xnas_night_assessment']
                    self.assertEqual(missing['status'], 'UNKNOWN')
                    self.assertIn('order_terms_' + field, missing['unknown'])
                fact['terms'][field] = different
                with self.subTest(mode=mode, conflict=field):
                    conflict = handoff(exact, xnas_night=snapshot)['xnas_night_assessment']
                    self.assertEqual(conflict['status'], 'UNSUPPORTED')
                    self.assertIn('order_terms_' + field, conflict['unsupported'])
                fact['terms'][field] = saved
            fact['terms']['limit_price'] = 43.62
            self.assertEqual(handoff(exact, xnas_night=snapshot)['xnas_night_assessment']['status'], 'UNKNOWN')
            del fact['terms']
            self.assertEqual(handoff(exact, xnas_night=snapshot)['xnas_night_assessment']['status'], 'UNKNOWN')

    def test_partial_and_unfilled_orders_expire_without_reentry(self):
        doc = packet()
        doc['events'].append(dict(type='cancel_request', id='cancel', at=FILL, order_id='one'))
        receipt = replay(doc)
        self.assertEqual(list(receipt['orders']), ['one'])
        self.assertEqual(receipt['orders']['one']['state'], 'CANCELLED_AT_SESSION_END')
        self.assertEqual(receipt['orders']['one']['cancelled_at'], CLOSE)
        self.assertEqual(receipt['orders']['one']['filled'], '3')
        self.assertEqual(receipt['cash']['USD'], '170')
        self.assertEqual(receipt['live_orders_submitted'], 0)
        doc['events'] = doc['events'][:2]
        self.assertEqual(replay(doc)['orders']['one']['filled'], '0')
        doc['as_of'] = FILL
        self.assertEqual(replay(doc)['orders']['one']['state'], 'OPEN')

    def test_fill_evidence_coverage_and_boundary(self):
        for case in ('halt', 'missing_account', 'stale_evidence', 'regular_only', 'no_quote_source',
                     'other_venue', 'prior_session_quote', 'fractional_fill', 'ioc', 'after_cutoff'):
            with self.subTest(case=case):
                doc = packet()
                quote, entry, fill = doc['events']
                if case == 'halt':
                    fill['night_evidence']['checks']['trading_active']['status'] = 'UNSUPPORTED'
                if case == 'missing_account':
                    del entry['night_evidence']['checks']['account_access']
                if case == 'stale_evidence':
                    fill['night_evidence']['at'] = ORDER
                if case == 'regular_only':
                    quote['feed_coverage']['kind'] = 'regular_only'
                if case == 'no_quote_source':
                    quote['feed_coverage']['source'] = ''
                if case == 'other_venue':
                    quote['venue'] = 'OTHER'
                if case == 'prior_session_quote':
                    quote['at'] = '2026-12-07T03:54:36-05:00'
                    for event in (entry, fill):
                        event['at'] = event['night_evidence']['at'] = event['at'].replace('12-07', '12-08')
                    doc.update(as_of=fill['at'], max_quote_age_seconds=100000)
                if case == 'ioc':
                    entry['time_in_force'] = entry['night_evidence']['time_in_force'] = 'IOC'
                    entry['night_evidence']['checks']['order_terms']['terms']['time_in_force'] = 'IOC'
                if case == 'fractional_fill':
                    doc['instruments'][0]['quantity_step'] = '0.5'
                    fill['quantity'] = '0.5'
                if case == 'after_cutoff':
                    fill['at'] = fill['night_evidence']['at'] = CLOSE
                with self.assertRaisesRegex(ValueError, 'XNAS_NIGHT|NOT_FILLABLE|TIF_NOT_MODELLED'):
                    replay(doc)

    def test_paper_rechecks_original_order_terms_on_entry_and_partial_fill(self):
        for index in (1, 2):
            packet_in = packet()
            terms = packet_in['events'][index]['night_evidence']['checks']['order_terms']['terms']
            del terms['limit_price']
            with self.assertRaisesRegex(ValueError, 'XNAS_NIGHT_UNKNOWN:order_terms_limit_price'):
                replay(packet_in)
            terms['limit_price'] = '10.00'
            terms['quantity'] = '3'
            with self.assertRaisesRegex(ValueError, 'XNAS_NIGHT_UNSUPPORTED:order_terms_quantity'):
                replay(packet_in)
