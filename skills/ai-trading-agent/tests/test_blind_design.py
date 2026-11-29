import hashlib
import json
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from blind_design import design
import quant_workbench


class BlindDesignTests(unittest.TestCase):
    def test_workbench_exposes_design_and_builds_unscored_kits(self):
        self.assertIn('design CAMPAIGN', quant_workbench.operation_catalog()['blind_comparison']['prepare'])
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            skill = directory / 'skill'
            skill.mkdir()
            (skill / 'SKILL.md').write_bytes(b'Demonstration skill')
            files = {'SKILL.md': hashlib.sha256(b'Demonstration skill').hexdigest()}
            (skill / 'PACKAGE-MANIFEST.json').write_text(json.dumps({'files': files}))
            source = directory / 'campaign.json'
            job = dict(id='correction', operation='validation.holm', inputs={'p_values': [0.1]})
            source.write_text(json.dumps(dict(schema_version=1, contract={'prompt': 'Study'}, jobs=[job])))
            command = ['quant_workbench.py', 'design', str(source), '--private-output-dir', str(directory)]
            stdout = StringIO()
            with patch.object(sys, 'argv', command), redirect_stdout(stdout), \
                    patch('blind_design.design', partial(design, skill_root=skill)):
                quant_workbench.main()
            result = json.loads(stdout.getvalue())
            self.assertEqual((result['observed_arms'], result['pair_status']), ([], 'UNEVALUATED'))
            with ZipFile(result['common_kit']) as common, ZipFile(result['private_worksheets']) as private:
                self.assertEqual(common.read('inputs/campaign.json'), source.read_bytes())
                self.assertEqual(set(private.namelist()), {'A.json', 'B.json', 'pair.json', 'COORDINATOR.txt'})
                self.assertFalse(set(private.namelist()) & set(common.namelist()))
                for arm in ('A', 'B'):
                    worksheet = json.loads(private.read(arm + '.json'))
                    self.assertIsNone(worksheet['original'])
                    self.assertIn('explanation_and_sources', worksheet['findings']['correction'])

    def test_workbench_distinguishes_incomplete_comparison_and_design_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            source = directory / 'bundle.json'
            source.write_text('{}')
            with patch.object(sys, 'argv', ['quant_workbench.py', 'compare', str(source)]):
                with self.assertRaisesRegex(ValueError, 'SECOND_BUNDLE_REQUIRED.*design CAMPAIGN'):
                    quant_workbench.main()
            for args in (['design', str(source)], ['design', str(source), str(source), '--private-output-dir', str(directory)],
                         ['design', str(source), '--private-output-dir', str(directory), '--output', str(source)],
                         ['operations', '--private-output-dir', str(directory)]):
                with self.subTest(args=args), patch.object(sys, 'argv', ['quant_workbench.py', *args]), \
                        redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                    quant_workbench.main()
                self.assertEqual(error.exception.code, 2)
            self.assertEqual(set(directory.iterdir()), {source})

    def test_builds_separate_deliverables_from_only_selected_campaign(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            skill = root / 'skill'
            skill.mkdir()
            (skill / 'SKILL.md').write_bytes(b'Test skill')
            files = {'SKILL.md': hashlib.sha256(b'Test skill').hexdigest()}
            (skill / 'PACKAGE-MANIFEST.json').write_text(json.dumps({'files': files}))
            (root / 'neighbor.txt').write_text('Private material outside the input')
            job = dict(id='adjustment', operation='validation.holm', inputs={'p_values': [0.03, 0.07]})
            source = root / 'source.json'
            source.write_text(json.dumps(dict(schema_version=1, contract={'prompt':'Offline study'}, jobs=[job])))
            result = design(source, root, skill_root=skill)
            self.assertEqual(result['observed_arms'], [])
            self.assertEqual(result['pair_status'], 'UNEVALUATED')
            with ZipFile(root / 'common.zip') as common, ZipFile(root / 'coordinator.zip') as private:
                self.assertEqual(common.read('inputs/campaign.json'), source.read_bytes())
                prepared = json.loads(common.read('inputs/prepared.json'))
                self.assertEqual(prepared['jobs'][0]['inputs']['alpha'], 0.05)
                self.assertIn(b'quant_workbench.py run', common.read('inputs/instructions.txt'))
                self.assertNotIn('neighbor.txt', common.namelist())
                self.assertEqual(set(private.namelist()), {'A.json', 'B.json', 'pair.json', 'COORDINATOR.txt'})
                self.assertFalse(set(private.namelist()) & set(common.namelist()))
            self.assertEqual(result, design(source, root, skill_root=skill))
            (root / 'common.zip').unlink()
            (root / 'coordinator.zip').write_bytes(b'original')
            with self.assertRaises(ValueError):
                design(source, root, skill_root=skill)
            self.assertFalse((root / 'common.zip').exists())
            self.assertEqual((root / 'coordinator.zip').read_bytes(), b'original')
            document = json.loads(source.read_bytes())
            document['jobs'][0]['answer'] = 5
            source.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, 'EXPECTED_INPUT_ONLY_WORKBENCH_CAMPAIGN'):
                design(source, root, skill_root=skill)


if __name__ == '__main__':
    unittest.main()
