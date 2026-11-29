from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from report_facts import digest, pointer
from stored_quant_report import raw_hash, report


def bundle(levels):
    periods=[dict(start=f'2032-10-{i+1:02}T00:00:00Z',end=f'2032-10-{i+2:02}T00:00:00Z') for i in range(len(levels))]
    source=dict(initial_equity=100,periods=periods)
    job=dict(id='sim',operation='backtest.portfolio',inputs={'document':source})
    inputs=dict(jobs=[job],contract={'horizon_id':'example'})
    native=dict(status='SIMULATED',input_sha256=digest(source),
                curve=[dict(t,equity=v) for t,v in zip(periods,levels)])
    result=dict(id='sim',operation='backtest.portfolio',status='COMPUTED',result=native,
                resolved_inputs_sha256=digest(job['inputs']))
    output=dict(results=[result],contract_sha256=digest(inputs['contract']),input_sha256=digest(inputs),implementation_sha256='f'*64)
    return dict(input=inputs,result=output,result_sha256=digest(output))


def render(doc):
    return report(json.dumps(doc).encode(),include_source_text=True)


class StoredReportTests(unittest.TestCase):
    def test_drawdown_from_running_peak_then_recovery(self):
        doc=bundle([140,98,154])
        facts,markdown=render(doc)
        summary=facts['sampled_modeled_equity_drawdowns'][0]
        self.assertAlmostEqual(summary['value'],0.3)
        self.assertEqual(summary['samples'],4)
        self.assertEqual([pointer(doc,x['equity_pointer']) for x in summary['observations']],[100,140,98,154])
        self.assertEqual(summary['source_artifact_sha256'],facts['source_artifact_sha256'])
        self.assertIn('30.00000000%',markdown)
        self.assertFalse(facts['calculation_replayed'])

    def test_expected_hash_rejects_substitute_and_preserves_exact_encoding(self):
        doc=bundle([80])
        raw=json.dumps(doc,indent=4).encode()
        self.assertEqual(report(raw,raw_hash(raw))[0]['source_artifact_sha256'],raw_hash(raw))
        with self.assertRaisesRegex(ValueError,'SHA-256 differs'):
            report(json.dumps(doc).encode(),raw_hash(raw))
        self.assertAlmostEqual(report(raw)[0]['sampled_modeled_equity_drawdowns'][0]['value'],0.2)

    def test_invalid_series_do_not_acquire_calculated_loss(self):
        for change in ('missing_level','invalid_level','period_mismatch','ambiguous_id','changed_input','empty_path','bad_result_hash'):
            with self.subTest(change=change):
                doc=bundle([107,105])
                inp=doc['input']; res=doc['result']; port=res['results'][0]; marks=port['result']['curve']
                if change=='missing_level': del marks[0]['equity']
                if change=='invalid_level': marks[0]['equity']=True
                if change=='period_mismatch': marks[1]['end']='2032-11-01T00:00:00Z'
                if change=='ambiguous_id': res['results'].append(deepcopy(port))
                if change=='changed_input': inp['jobs'][0]['inputs']['document']['initial_equity']=20
                if change=='empty_path': marks.clear()
                doc['result_sha256']='0'*64 if change=='bad_result_hash' else digest(res)
                rows=render(doc)[0]['sampled_modeled_equity_drawdowns']
                self.assertTrue(all(x['status']=='UNAVAILABLE' and x['value'] is None for x in rows))

    def test_original_rejections_and_discrepancies_retained(self):
        doc=bundle([110,88])
        row=doc['result']['results'][0]
        row['result']['metrics']={'max_drawdown':0.75}
        doc['result_sha256']=digest(doc['result'])
        summary=render(doc)[0]['sampled_modeled_equity_drawdowns'][0]
        self.assertFalse(summary['stored_metric_matches'])
        self.assertAlmostEqual(summary['value'],0.2)
        self.assertEqual(summary['stored_metric'],0.75)
        row.update(status='REJECTED',reason='invalid original input')
        doc['result_sha256']=digest(doc['result'])
        facts,_=render(doc)
        summary=facts['sampled_modeled_equity_drawdowns'][0]
        self.assertEqual(summary['status'],'NOT_COMPUTED')
        self.assertIsNone(summary['value'])
        self.assertEqual(pointer(doc,summary['reason_pointer']),'invalid original input')


if __name__=='__main__':
    unittest.main()
