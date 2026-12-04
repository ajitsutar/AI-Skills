"""Offline public entry points and historical source-cutoff boundaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import market_sources
import trading_calendar
import vqm_research


class PortableResearch(unittest.TestCase):
    def command(self, script, *args):
        return subprocess.run([sys.executable, '-B', '-S', str(ROOT/'scripts'/script), *args],
                              env=dict(os.environ, PYTHONTZPATH='', AI_TRADING_NETWORK_MODE='offline'),
                              text=True, encoding='utf-8', capture_output=True)

    def test_native_normalized_replay_in_standard_library(self):
        snapshot = ROOT/'examples/fictional-normalized-snapshot.json'
        full = vqm_research.calculate(json.loads(snapshot.read_bytes()))
        result = self.command('vqm_research.py', str(snapshot))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), full)
        self.assertEqual(len(full['scores']), 8)

    def test_preflight_separates_replay_from_provider_and_fit(self):
        result = self.command('research_preflight.py')
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['package_integrity']['status'], 'VERIFIED')
        self.assertEqual(report['public_research'], 'AVAILABLE_FROZEN_REPLAY_ONLY')
        self.assertTrue(report['research_routes']['volatility_baselines']['available'])
        self.assertFalse(report['research_routes']['fresh_public_vqm']['dependencies_available'])
        task = self.command('research_preflight.py', '--require-garch')
        self.assertEqual(task.returncode, 2)
        self.assertEqual(json.loads(task.stdout)['blocked'], ['garch'])

    def test_archive_limits_early_close_and_evening_instant(self):
        with patch.dict(sys.modules, {'exchange_calendars': None}):
            rows = trading_calendar.sessions('2026-11-26', '2026-11-27')
            self.assertEqual([(r['date'],r['close']) for r in rows],
                             [('2026-11-27','2026-11-27T18:00:00+00:00')])
            self.assertEqual(vqm_research.session_grid('2026-12-04T00:15:00Z')[-1]['date'], '2026-12-03')
            self.assertEqual(len(vqm_research.session_grid('2001-01-08T22:00:00Z')), 253)
            for exchange, end in [('XNYS','2026-12-04'),('XLON','2026-12-03')]:
                with self.subTest(exchange=exchange), self.assertRaises(ModuleNotFoundError):
                    trading_calendar.sessions('2026-12-02', end, exchange)

    def test_timezone_failure_inside_native_backend(self):
        import exchange_calendars
        with patch.object(exchange_calendars, 'get_calendar', side_effect=ZoneInfoNotFoundError('UTC')):
            self.assertEqual(trading_calendar.sessions('2018-12-05','2018-12-05'), [])

    def test_retained_bars_reconcile_clock_holidays_and_availability(self):
        first, holiday, last = '2026-11-25', '2026-11-26', '2026-11-27'
        closes = {first:'21:00',holiday:'21:00',last:'18:00'}
        def parse(days, *, late_source=False, wrong_close=False):
            observed = '2026-11-29T00:00:00Z' if late_source else '2026-11-28T00:00:00Z'
            windows = {day:dict(start_at=day+'T14:30:00Z',end_at=day+'T'+
                              ('21:00' if wrong_close else close)+':00Z') for day,close in closes.items()}
            csv = 'date,o,h,l,c,v\n' + ''.join(d+',2,4,1,3,50\n' for d in days)
            doc = dict(schema_version=1, adapter='daily_bars_csv', ticker='DEMO', text=csv, raw_complete=True,
                       source=dict(id='fixture',url='https://example.invalid/prices',retrieved_at=observed,observed_at=observed),
                       as_of='2026-11-28T12:00:00Z',columns=dict(date='date',open='o',high='h',low='l',close='c',volume='v'),
                       bar_context=dict(feed_id='fixture',currency='USD',price_basis='raw',volume_basis='shares',volume_unit='shares',
                                        comparison_group='day',role='current',adjustment_basis='raw',sessions=windows,
                                        expected_xnys_range={'start':first,'end':last}))
            result = market_sources.parse(doc)
            return result['adapter_metadata']['session_coverage'], {r['payload']['session_date'] for r in result['records'] if r['eligible']}
        coverage, eligible = parse([first,last])
        self.assertTrue(coverage['complete_requested_range_at_cutoff'])
        self.assertEqual(eligible, {first,last})
        self.assertEqual(parse([first])[0]['missing_completed_sessions'], [last])
        coverage, eligible = parse([first,holiday,last],wrong_close=True)
        self.assertEqual(eligible,{first})
        self.assertEqual(coverage['unexpected_session_dates'],[holiday])
        self.assertEqual(coverage['invalid_completed_sessions'],[last])
        coverage, eligible = parse([first,last],late_source=True)
        self.assertTrue(coverage['structurally_complete_requested_range'])
        self.assertFalse(coverage['complete_requested_range_at_cutoff'])
        self.assertEqual(eligible,set())
