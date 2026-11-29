"""Deliver frozen input and private worksheets through regular declared-comparison workflows."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import quant_report
import quant_workbench


def campaign():
    return {'schema_version': 1, 'contract': {'prompt': 'Compare the same inputs', 'base_currency': 'USD',
            'horizon_id': 'P1Y', 'as_of': '2030-01-01T00:00:00Z', 'purpose': 'Independent study',
            'comparison_mode': 'blind'}, 'jobs': [{'id': 'risk', 'operation': 'validation.holm',
                                                   'inputs': {'p_values': [0.9, 0.03]}}]}


class ComparisonDeliveryTests(unittest.TestCase):
    def test_contract_modes_and_structured_identifiers(self):
        for purpose in ('cross_model_research_comparison', 'BLINDED_EVALUATION', 'Cross-Model-Test'):
            self.assertTrue(quant_workbench.comparison_requested({'purpose': purpose}))
        for purpose in ('cross_model_forecast', 'not_cross_model_test', 'compare my models later', 'ordinary'):
            self.assertFalse(quant_workbench.comparison_requested({'purpose': purpose}))
        self.assertFalse(quant_workbench.comparison_requested({'purpose':'CROSS_MODEL_TEST','comparison_mode':'none'}))

    def test_native_report_and_compact_verify_deliver_unscored_separate_archives(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root/'campaign.json'
            source.write_text(json.dumps(campaign()), encoding='utf-8')
            for compact in (False, True):
                out = root/('compact' if compact else 'ordinary')
                result = quant_report.run(source, out, compact_evidence=compact)
                binding = result['comparison_delivery']
                self.assertEqual((binding['observed_arms'], binding['pair_status']), ([], 'UNEVALUATED'))
                with ZipFile(out/'common.zip') as common, ZipFile(out/'coordinator.zip') as private:
                    self.assertEqual(common.read('inputs/campaign.json'), source.read_bytes())
                    self.assertNotIn('A.json', common.namelist())
                    self.assertTrue({'A.json','B.json','pair.json'} <= set(private.namelist()))
                    self.assertIsNone(json.loads(private.read('A.json'))['original'])
                self.assertEqual(quant_report.verify(out)['status'], 'REPLAY_AND_REPORT_MATCH')
                (out/'coordinator.zip').write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    quant_report.verify(out)
                with self.assertRaises(ValueError):
                    quant_report.run(source, out, compact_evidence=compact)
                self.assertEqual((out/'coordinator.zip').read_bytes(), b'changed')

    def test_private_contract_and_noncomparison(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            src = root/'source.json'
            doc = campaign()
            doc['contract']['private_assessment'] = 'withhold this'
            src.write_text(json.dumps(doc), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'REVIEW_EXTRA_CONTRACT_FIELDS'):
                quant_report.run(src,root/'not-created')
            self.assertFalse((root/'not-created').exists())
            doc['contract']['comparison_mode']='none'
            src.write_text(json.dumps(doc), encoding='utf-8')
            receipt=quant_report.run(src,root/'ordinary')
            self.assertNotIn('comparison_delivery',receipt)
            self.assertFalse((root/'ordinary/common.zip').exists())

    def test_workbench_stream_stays_a_bundle_and_private_directory_creates_both(self):
        with TemporaryDirectory() as temporary:
            root=Path(temporary).resolve()
            source=root/'campaign.json'
            source.write_text(json.dumps(campaign()), encoding='utf-8')
            for extra in ([],['--private-output-dir',str(root)]):
                with redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out, \
                        patch.object(sys,'argv',['quant_workbench.py','run',str(source),*extra]):
                    quant_workbench.main()
                self.assertIn('result_sha256',json.loads(out.getvalue()))
                self.assertIn('coordinator.zip' if extra else '--private-output-dir',err.getvalue())
                self.assertEqual((root/'common.zip').exists(),bool(extra))
                self.assertEqual((root/'coordinator.zip').exists(),bool(extra))


if __name__=='__main__':
    unittest.main()

