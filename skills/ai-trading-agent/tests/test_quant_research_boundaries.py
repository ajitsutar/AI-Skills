"""Numerical, historical-cutoff and implementation-identity regression cases."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import factor_research
import quant_validation
import quant_workbench
import report_facts


def job(operation, inputs, cutoff='2026-01-31T23:00:00-05:00'):
    contract = dict(prompt='Check supplied observations', purpose='research',
                    base_currency='USD', horizon_id='test', as_of=cutoff)
    return quant_workbench.run(dict(schema_version=1, contract=contract, jobs=[
        dict(id='case', operation=operation, inputs=inputs)]))['results'][0]


class QuantResearchBoundaries(unittest.TestCase):
    def test_vintage_cannot_move_beyond_contract_instant_or_local_date(self):
        vintage = dict(value_id='series', source_ref='fixture', first_publication='2026-01-30',
                       superseded_at=None, basis_from=None, basis_until=None)
        def check(precision, cutoff, publication):
            document = dict(vintage, precision=precision, as_of=cutoff, first_publication=publication)
            return job('data.vintage_eligibility', dict(document=document))
        for precision, when, publication in [('date', '2026-02-01', '2026-01-30'),
                ('timestamp', '2026-02-01T04:00:01Z', '2026-02-01T03:00:00Z')]:
            with self.subTest(when=when):
                self.assertIn('FUTURE_VINTAGE_CUTOFF', check(precision, when, publication)['reason'])
        self.assertEqual(check('date', '2026-01-31', '2026-01-31')['result']['status'], 'UNRESOLVED')
        self.assertEqual(check('timestamp', '2026-02-01T04:00:00Z', '2026-02-01T04:00:00Z')
                         ['result']['status'], 'CONDITIONAL_ELIGIBLE')

    def test_degenerate_excess_return_inference_and_promotion(self):
        for level in (0.01, -0.01, 0.125, 0., 1e-100):
            with self.subTest(level=level), self.assertRaisesRegex(ValueError, 'DEGENERATE_MEAN_VARIANCE'):
                quant_validation.hac_mean([level] * 20, 2)
            with self.subTest(sharpe_level=level), self.assertRaisesRegex(ValueError, 'ZERO_VARIANCE'):
                quant_validation.sharpe_evidence([level] * 20, [0.5], 1, True)
        observations = [dict(timestamp=f'2026-01-{i:02d}T16:00:00Z', **{'return': 0.01})
                        for i in range(1, 21)]
        evidence = dict(units='net_excess_return_decimal', all_variants_disclosed=True,
                        trial_registry_sha256='a'*64, input_data_hashes=['b'*64], selected_trial='flat',
                        trials=[dict(id='flat', observations=observations)],
                        parameters_frozen_at='2025-12-31T16:00:00Z', test_start=observations[0]['timestamp'],
                        test_end=observations[-1]['timestamp'])
        criteria = dict(minimum_observations=20, max_holm_p=.05, hac_lags=1,
                        bootstrap_block_length=2, bootstrap_replications=100, bootstrap_seed=5)
        result = job('validation.promotion', dict(evidence=evidence, criteria=criteria))
        self.assertEqual(result['status'], 'REJECTED_INPUT')
        self.assertIn('DEGENERATE_MEAN_VARIANCE', result['reason'])
        returns = [.01, .0100000000001, .01] * 8
        original = quant_validation.hac_mean(returns, 1)
        scaled = quant_validation.hac_mean([v * 8 for v in returns], 1)
        self.assertGreater(original['standard_error_hac'], 0)
        self.assertAlmostEqual(scaled['standard_error_hac']/original['standard_error_hac'], 8)

    def test_sector_scores_depend_on_observed_dispersion_after_clipping(self):
        def normalized(values, lower=0, upper=1):
            rows = [dict(id=str(i), sector='A', available_at='2025-01-01T00:00:00Z',
                         values={'yield': v}) for i, v in enumerate(values)]
            return factor_research.normalize(rows, ['yield'], '2025-01-02T00:00:00Z', lower, upper)
        for level, n in [(0.1, 3), (0.125, 9), (-0.1, 5)]:
            out = normalized([level] * n + [None])
            self.assertEqual([r['values']['yield'] for r in out['rows']], [0.] * n + [None])
            self.assertEqual(out['parameters'][0]['mean'], level)
            self.assertEqual(out['parameters'][0]['status'], 'CONSTANT_ZERO_SCORE')
        self.assertEqual(normalized([0, .1, .1, .1, 1], .25, .75)['parameters'][0]['population_std'], 0)
        out = normalized([.1, math.nextafter(.1, 1), .1])
        scores = [r['values']['yield'] for r in out['rows']]
        self.assertGreater(scores[1], 0)
        self.assertAlmostEqual(sum(scores), 0)
        self.assertAlmostEqual(sum(s*s for s in scores)/3, 1)

    def test_alpha_and_loading_have_distinct_output_keys(self):
        obs = [dict(timestamp=f'2026-01-{i:02d}T16:00:00Z', excess_return=.002+1.5*i/1000,
                    factors={'market': i/1000, 'intercept': i/1000}) for i in range(1, 21)]
        regular = job('validation.factors', dict(observations=obs, factor_names=['market']))['result']
        self.assertAlmostEqual(regular['coefficients']['intercept'], .002)
        self.assertAlmostEqual(regular['coefficients']['market'], 1.5)
        self.assertEqual(set(regular['standard_errors_hac']), {'intercept','market'})
        reserved = job('validation.factors', dict(observations=obs, factor_names=['intercept']))
        self.assertIn('RESERVED_FACTOR_NAME:intercept', reserved['reason'])

    def test_fingerprint_tracks_routed_helper_manifest_and_new_helper(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'scripts').mkdir()
            manifest = root/'PACKAGE-MANIFEST.json'
            manifest.write_text(json.dumps({'version': '1'}), encoding='utf-8')
            helper = root/'scripts/trade_cash_plan.py'
            helper.write_bytes(b'value = 1\n')
            with patch.object(quant_workbench, 'ROOT', root), patch.object(report_facts, 'ROOT', root):
                def fingerprint():
                    code = quant_workbench.implementation_hash()
                    self.assertEqual(code, report_facts.quant_hash())
                    return code
                original = fingerprint()
                helper.write_bytes(b'value = 1\r\n')
                self.assertEqual(original, fingerprint())
                helper.write_bytes(b'value = 2\n')
                changed = fingerprint()
                self.assertNotEqual(original, changed)
                (root/'scripts/new_helper.py').write_bytes(b'value = 2\n')
                added = fingerprint()
                self.assertNotEqual(added, changed)
                manifest.write_text(json.dumps({'version': '2'}), encoding='utf-8')
                self.assertNotEqual(added, fingerprint())
                for name in ('vintage_eligibility.py', 'terminal_return_coverage.py'):
                    with self.subTest(report_dependency=name):
                        dependency = root/'scripts'/name
                        dependency.write_bytes(b'value = 1\n')
                        before_edit = fingerprint()
                        dependency.write_bytes(b'value = 2\n')
                        self.assertNotEqual(before_edit, fingerprint())
