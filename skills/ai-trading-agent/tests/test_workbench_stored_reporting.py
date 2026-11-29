import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import portfolio_backtest
import quant_workbench
from report_facts import digest, pointer
from stored_quant_report import raw_hash
from test_stored_benchmark_comparison import modeled_bundle


def simulation(returns, benchmarks):
    periods = [dict(start=f'2032-10-{i+1:02}T00:00:00Z', end=f'2032-10-{i+2:02}T00:00:00Z',
                    returns={'S':value}, tradable={'S':True}, cash_return=0, benchmark_return=bench)
               for i,(value,bench) in enumerate(zip(returns,benchmarks))]
    return dict(symbols=['S'], initial_equity=100, initial_weights=[1], cash_floor=0,
                return_basis='total_return_decimal', universe_evidence='fixture membership',
                corporate_action_evidence='fixture total returns', periods=periods)


class WorkbenchStoredReporting(unittest.TestCase):
    def test_measured_opening_peak_loss_recovery_and_compounded_benchmark(self):
        doc = simulation([0.2,-0.5,1.2],[0.1,-0.2,0.25])
        result = portfolio_backtest.simulate(doc)
        row = result['sampled_performance']
        self.assertEqual(row['opening_mark'], {'at':result['curve'][0]['start'],'equity':100})
        self.assertEqual(row['closing_mark']['at'], result['curve'][-1]['end'])
        self.assertAlmostEqual(row['closing_mark']['equity'], 132)
        self.assertEqual(row['equity_mark_count'], 4)
        self.assertAlmostEqual(row['portfolio_return_fraction'], 0.32)
        self.assertAlmostEqual(row['compounded_benchmark_return_fraction'], 0.10)
        self.assertAlmostEqual(row['portfolio_minus_benchmark_percentage_points'], 22)
        dd = row['sampled_max_drawdown']
        self.assertEqual(dd['peak_mark']['at'], result['curve'][0]['end'])
        self.assertEqual(dd['trough_mark']['at'], result['curve'][1]['end'])
        self.assertAlmostEqual(dd['loss_fraction'], 0.5)

    def test_opening_counts_for_single_up_down_or_total_loss(self):
        for fraction in (0.1,-0.25,-1.0):
            with self.subTest(fraction=fraction):
                doc=simulation([fraction],[0])
                row=portfolio_backtest.simulate(doc)['sampled_performance']
                self.assertEqual(row['equity_mark_count'],2)
                dd=row['sampled_max_drawdown']
                self.assertAlmostEqual(dd['loss_fraction'],max(0,-fraction))
                self.assertEqual(dd['peak_mark'],row['opening_mark'])
                self.assertEqual(dd['trough_mark'],row['closing_mark'] if fraction<0 else row['opening_mark'])
        invalid=simulation([0.02,0.03],[0,0])
        invalid['periods'][1]['start']='2032-10-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError,'PERIODS_MUST_BE_CONTIGUOUS'):
            portfolio_backtest.simulate(invalid)

    def test_stored_cli_reports_two_curves_and_replays_neither(self):
        doc=modeled_bundle([120,90],[0.01,0.05])
        second=modeled_bundle([110],[0.03])
        job=second['input']['jobs'][0]
        result=second['result']['results'][0]
        job['id']=result['id']='second'
        del result['result']['curve'][0]['equity']
        doc['input']['jobs'].append(job)
        doc['result']['results'].append(result)
        doc['result']['input_sha256']=digest(doc['input'])
        doc['result_sha256']=digest(doc['result'])
        raw=json.dumps(doc,indent=1).encode()
        with tempfile.TemporaryDirectory() as owned:
            root=Path(owned).resolve()
            source=root/'bundle.json'
            source.write_bytes(raw)
            directory=root/'delivery'
            directory.mkdir()
            command=['quant_workbench.py','report',str(source),'--private-output-dir',str(directory),'--expected-sha256',raw_hash(raw)]
            for suffix in ([],['--verify-existing']):
                with patch.object(sys,'argv',command+suffix),contextlib.redirect_stdout(io.StringIO()) as stdout:
                    quant_workbench.main()
                self.assertEqual(json.loads(stdout.getvalue())['source_sha256'],raw_hash(raw))
            facts=json.loads((directory/'facts.json').read_bytes())
            self.assertFalse(facts['calculation_replayed'])
            valid,invalid=facts['sampled_modeled_equity_drawdowns']
            self.assertAlmostEqual(valid['value'],.25)
            self.assertEqual(invalid['status'],'UNAVAILABLE')
            for item in facts['job_evidence']:
                self.assertEqual(pointer(doc,item['pointers']['job'])['id'], item['job_id'])
                self.assertIn(item['pointers']['job'],(directory/'report.md').read_text('utf-8'))
            with patch.object(sys,'argv',['quant_workbench.py','verify',str(source)]),contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaisesRegex(ValueError,'^IMPLEMENTATION_MISMATCH$'):
                    quant_workbench.main()
            self.assertIn('quant_workbench.py report',err.getvalue())
            self.assertIn('--expected-sha256',err.getvalue())
            with patch.object(sys,'argv',command[:-1]+['0'*64]),self.assertRaisesRegex(ValueError,'SHA-256 differs'):
                quant_workbench.main()


if __name__=='__main__':
    unittest.main()
