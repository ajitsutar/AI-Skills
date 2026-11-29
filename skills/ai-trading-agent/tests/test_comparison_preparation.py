"""Prepare blind study inputs from the raw campaign and explain an omitted private destination."""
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


class ComparisonPreparationTests(unittest.TestCase):
    def case(self, root, comparing=True):
        contract = dict(prompt='Compare methods', purpose='independent', as_of='2030-01-02T12:00:00Z',
                        base_currency='USD', horizon_id='P1Y', comparison_mode='blind' if comparing else 'none')
        source=root/"desk's input.json"
        source.write_text(json.dumps(dict(schema_version=1,contract=contract,
            jobs=[dict(id='a',operation='validation.holm',inputs={'p_values':[0.4,0.2]})])),encoding='utf-8')
        return source

    def invoke(self, module, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, patch.object(sys,'argv',[module.__file__,*map(str,args)]):
            module.main()
        return out.getvalue(),err.getvalue()

    def test_prepare_has_exact_local_command_and_early_opt_in_uses_original_bytes(self):
        with TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            source=self.case(root)
            prepared=root/'prepared.json'
            _,note=self.invoke(quant_workbench,'prepare',source,'--output',prepared)
            self.assertIn(quant_workbench.comparison_command(source),note)
            self.assertIn('coordinator.zip',note)
            self.assertFalse(list(root.glob('*.zip')))
            private=root/'private';private.mkdir()
            second=root/'prepared-again.json'
            self.invoke(quant_workbench,'prepare',source,'--output',second,'--private-output-dir',private)
            self.assertEqual(prepared.read_bytes(),second.read_bytes())
            with ZipFile(private/'common.zip') as shared, ZipFile(private/'coordinator.zip') as separate:
                self.assertEqual(shared.read('inputs/campaign.json'),source.read_bytes())
                self.assertEqual(json.loads(shared.read('inputs/prepared.json')),json.loads(prepared.read_bytes()))
                self.assertNotIn('A.json',shared.namelist())
                self.assertIsNone(json.loads(separate.read('A.json'))['original'])
                self.assertIsNone(json.loads(separate.read('B.json'))['original'])

    def test_failure_preserves_destination_and_ordinary_prepare_is_quiet(self):
        with TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            source=self.case(root,False)
            ready=root/'prepared.json'
            self.assertEqual(self.invoke(quant_workbench,'prepare',source,'--output',ready),('',''))
            with self.assertRaises(SystemExit):
                self.invoke(quant_workbench,'prepare',source,'--private-output-dir',root)
            source=self.case(root)
            kept=ready.read_bytes()
            with self.assertRaises(ValueError):
                self.invoke(quant_workbench,'prepare',source,'--output',ready,'--private-output-dir',root)
            self.assertEqual(ready.read_bytes(),kept)
            self.assertFalse(list(root.glob('*.zip')))

    def test_missing_report_destination_names_existing_versus_new_scope(self):
        with patch.object(sys,'argv',['quant_report.py','run','prepared.json']), redirect_stderr(StringIO()) as err:
            with self.assertRaises(SystemExit) as stop:
                quant_report.main()
        self.assertEqual(stop.exception.code,2)
        self.assertIn('--private-output-dir NEW_DIRECTORY',err.getvalue())
        self.assertIn('original raw campaign',err.getvalue())
        self.assertNotIn('dependencies',err.getvalue())
