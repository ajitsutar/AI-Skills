from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from report_facts import digest, pointer
from test_stored_quant_report import bundle, render


def update_bindings(doc):
    inputs = doc['input']
    job_input = inputs['jobs'][0]['inputs']
    wrapper = doc['result']['results'][0]
    wrapper['result']['input_sha256'] = digest(job_input['document'])
    wrapper['resolved_inputs_sha256'] = digest(job_input)
    doc['result']['input_sha256'] = digest(inputs)
    doc['result_sha256'] = digest(doc['result'])


def modeled_bundle(levels,benchmarks):
    doc = bundle(levels)
    source = doc['input']['jobs'][0]['inputs']['document']
    source['return_basis'] = 'total_return_decimal'
    for period,value in zip(source['periods'],benchmarks):
        period['benchmark_return'] = value
    update_bindings(doc)
    return doc


def summary(doc):
    facts,text = render(doc)
    return facts['sampled_modeled_equity_drawdowns'][0],text


class StoredBenchmarkTests(unittest.TestCase):
    def test_compound_matched_periods_and_report_percentage_points(self):
        doc = modeled_bundle([90,105],[.25,-.20])
        drawdown,text = summary(doc)
        row = drawdown['matched_benchmark']
        self.assertEqual(row['status'],'CALCULATED')
        self.assertEqual(row['periods'],2)
        self.assertAlmostEqual(drawdown['value'],.10)
        self.assertAlmostEqual(row['benchmark_return_fraction'],0)
        self.assertAlmostEqual(row['portfolio_return_fraction'],.05)
        self.assertAlmostEqual(row['difference_percentage_points'],5)
        self.assertEqual([pointer(doc,p) for p in row['benchmark_return_pointers']],[.25,-.20])
        self.assertEqual(pointer(doc,row['return_basis_pointer']),'total_return_decimal')
        self.assertEqual(pointer(doc,row['initial_equity_pointer']),100)
        self.assertEqual(pointer(doc,row['final_equity_pointer']),105)
        self.assertIn('+5.000000 percentage points',text)
        self.assertIn('5.000000% of opening modeled equity',text)
        self.assertIn('2032-10-01T00:00:00Z to 2032-10-03T00:00:00Z',text)

    def test_single_period_negative_spread_and_conflicting_stored_values(self):
        doc = modeled_bundle([98],[.03])
        native = doc['result']['results'][0]['result']
        native.update(benchmark_total_return=.03,total_return_difference=.05,metrics={'total_return':-.02})
        update_bindings(doc)
        row,text = summary(doc)
        comp = row['matched_benchmark']
        self.assertAlmostEqual(comp['difference_percentage_points'],-5)
        self.assertIn('-5.000000 percentage points',text)
        checks = comp['stored_comparisons']
        self.assertTrue(checks['benchmark_total_return']['matches_calculation'])
        self.assertTrue(checks['total_return']['matches_calculation'])
        self.assertFalse(checks['total_return_difference']['matches_calculation'])
        self.assertEqual(pointer(doc,checks['total_return_difference']['pointer']),.05)
        self.assertIn('differs from this calculation',text)

    def test_missing_period_scale_or_bad_return_leaves_equity_drawdown_available(self):
        for invalid in ('missing','percent','bool','below_floor'):
            with self.subTest(invalid=invalid):
                doc = modeled_bundle([93,96],[.1,.04])
                source = doc['input']['jobs'][0]['inputs']['document']
                if invalid == 'missing':
                    del source['periods'][1]['benchmark_return']
                elif invalid == 'percent':
                    source['return_basis'] = 'percent'
                else:
                    source['periods'][1]['benchmark_return'] = True if invalid=='bool' else -1.1
                update_bindings(doc)
                drawdown,text = summary(doc)
                self.assertEqual(drawdown['status'],'CALCULATED')
                self.assertEqual(drawdown['matched_benchmark']['status'],'UNAVAILABLE')
                self.assertIsNone(drawdown['matched_benchmark']['difference_percentage_points'])
                self.assertIn('benchmark comparison unavailable',text)

    def test_mismatched_dates_rejected_job_and_tampered_input_never_get_returns(self):
        for invalid in ('timestamp','rejected','hash'):
            with self.subTest(invalid=invalid):
                doc = modeled_bundle([101],[0])
                wrapper = doc['result']['results'][0]
                if invalid=='timestamp':
                    wrapper['result']['curve'][0]['end']='2032-11-13T00:00:00Z'
                elif invalid=='rejected':
                    wrapper.update(status='REJECTED_INPUT',reason='unusable')
                else:
                    wrapper['resolved_inputs_sha256']='0'*64
                doc['result_sha256']=digest(doc['result'])
                row,text=summary(doc)
                self.assertNotEqual(row['status'],'CALCULATED')
                self.assertNotIn('matched_benchmark',row)
                self.assertNotIn('Portfolio minus benchmark was',text)


if __name__=='__main__':
    unittest.main()
