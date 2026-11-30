import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from blind_comparison import build, frontmatter_prefix
from blind_evaluation import DIMENSIONS, campaign, compare, prepare, template


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BlindKitTests(unittest.TestCase):
    def setUp(self):
        parent=Path(os.environ.get('RESEARCH_TEST_ROOT', tempfile.gettempdir()))
        self.root=(parent/('blind-kit-'+uuid4().hex)).resolve()
        self.root.mkdir()
        self.addCleanup(shutil.rmtree,self.root)
        self.skill = self.root / 'skill'
        self.inputs = self.root / 'inputs'
        self.skill.mkdir()
        self.inputs.mkdir()
        (self.skill/'SKILL.md').write_bytes(b'Portable test module')
        self.manifest = json.dumps({'files':{'SKILL.md':digest(b'Portable test module')}}).encode()
        (self.skill/'PACKAGE-MANIFEST.json').write_bytes(self.manifest)
        (self.inputs/'series.json').write_bytes(b'{"config":"test","values":[2,3]}')
        (self.inputs/'work.txt').write_bytes(b'Run the prescribed calculation and return raw results.')
        (self.inputs/'prior-response.txt').write_bytes(b'private previous result')
        self.plan=self.root/'plan.json'
        self.rows=[dict(path=name,sha256=digest((self.inputs/name).read_bytes()),roles=roles) for name,roles in
                   [('series.json',['contract','raw_input']),('work.txt',['commands','response_schema'])]]

    def make(self,filename):
        data=json.dumps({'inputs':self.rows}).encode()
        self.plan.write_bytes(data)
        return build(self.plan,digest(data),self.inputs,digest(self.manifest),self.root/filename,self.skill)

    def test_one_identical_kit_and_no_fake_results(self):
        first=self.make('one.zip')
        self.assertEqual(first,self.make('two.zip'))
        self.assertEqual((self.root/'one.zip').read_bytes(),(self.root/'two.zip').read_bytes())
        self.assertEqual(first['participants_observed'],0)
        self.assertEqual(first['agreement'],'UNEVALUATED')
        with zipfile.ZipFile(self.root/'one.zip') as archive:
            hashes=json.loads(archive.read('KIT-HASHES.json'))
            self.assertEqual(set(hashes),{'skill/SKILL.md','skill/PACKAGE-MANIFEST.json',
                                          'inputs/series.json','inputs/work.txt'})
            self.assertEqual(hashes,{n:digest(archive.read(n)) for n in hashes})

    def test_changed_input_or_skill_blocks_publication(self):
        (self.inputs/'work.txt').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'FROZEN_BYTES_DIFFER'):
            self.make('one.zip')
        self.assertFalse((self.root/'one.zip').exists())
        self.rows[1]['sha256']=digest(b'changed')
        (self.skill/'SKILL.md').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'FROZEN_BYTES_DIFFER'):
            self.make('one.zip')

    def test_stripped_frontmatter_produces_the_exact_pristine_archive(self):
        source = self.skill / 'SKILL.md'
        for label, newline in [('lf', b'\n'), ('crlf', b'\r\n')]:
            header = newline.join([b'---', b'name: sample', b'description: Test', b'---', b''])
            body = b'# Instructions' + newline + b'Keep this whitespace.  ' + newline
            canonical = header + newline + body
            self.assertEqual(frontmatter_prefix(canonical), header)
            self.manifest = json.dumps({'files': {'SKILL.md': digest(canonical)},
                                        'skill_md_frontmatter': header.decode('utf-8')}).encode()
            (self.skill / 'PACKAGE-MANIFEST.json').write_bytes(self.manifest)
            source.write_bytes(canonical)
            self.make(label + '-pristine.zip')
            expected = (self.root / (label + '-pristine.zip')).read_bytes()
            for number, installed in enumerate([newline + body, body]):
                with self.subTest(line_ending=label, separator_retained=number == 0):
                    source.write_bytes(installed)
                    name = f'{label}-host-{number}.zip'
                    self.make(name)
                    self.assertEqual((self.root / name).read_bytes(), expected)
                    with zipfile.ZipFile(self.root / name) as kit:
                        self.assertEqual(kit.read('skill/SKILL.md'), canonical)
                    self.assertEqual(source.read_bytes(), installed)

    def test_only_the_root_skill_metadata_can_be_recovered(self):
        header = b'---\nname: sample\ndescription: Test\n---\n'
        body = b'# Instructions\nPreserve every substantive byte.\n'
        canonical = header + b'\n' + body
        member = self.skill / 'SKILL.md'
        nested = self.skill / 'subskill' / 'SKILL.md'
        nested.parent.mkdir()
        nested.write_bytes(canonical)
        data = {'files': {'SKILL.md': digest(canonical), 'subskill/SKILL.md': digest(canonical)},
                'skill_md_frontmatter': header.decode('utf-8')}

        def set_manifest(values):
            self.manifest = json.dumps(values).encode()
            (self.skill / 'PACKAGE-MANIFEST.json').write_bytes(self.manifest)

        def rejected():
            with self.assertRaisesRegex(ValueError, 'FROZEN_BYTES_DIFFER'):
                self.make('bad.zip')
            self.assertFalse((self.root / 'bad.zip').exists())

        set_manifest(data)
        for installed in (body.replace(b'Preserve', b'Change'), body.rstrip(), b'\n\n' + body,
                          body.replace(b'\n', b'\r\n'), canonical.replace(b'name: sample', b'name: edited')):
            with self.subTest(installed=installed):
                member.write_bytes(installed)
                rejected()
        member.write_bytes(body)
        set_manifest(dict(data, skill_md_frontmatter=header.decode().replace('sample', 'other')))
        rejected()
        # Claiming a substantive line as part of the recovery header would restore
        # the original hash if the boundary were not independently checked.
        set_manifest(dict(data, skill_md_frontmatter=(header + b'\n# Instructions\n').decode()))
        member.write_bytes(body.split(b'\n', 1)[1])
        rejected()
        set_manifest({'files': data['files']})
        member.write_bytes(body)
        rejected()
        set_manifest(data)
        nested.write_bytes(body)
        rejected()
        nested.write_bytes(canonical)
        (self.inputs / 'SKILL.md').write_bytes(body)
        self.rows.append(dict(path='SKILL.md', sha256=digest(canonical), roles=['raw_input']))
        rejected()

    def test_evaluator_roles_missing_inputs_and_traversal(self):
        for invalid_roles in (['answer_key'], ['commands']):
            self.rows[1]['roles']=invalid_roles
            with self.assertRaises(ValueError):
                self.make('one.zip')
            self.assertFalse((self.root/'one.zip').exists())
        self.rows[1]['roles']=['commands','response_schema']
        self.rows[1]['path']='../plan.json'
        with self.assertRaisesRegex(ValueError,'PORTABLE_RELATIVE_NAME_REQUIRED'):
            self.make('one.zip')

    def test_preserve_existing_distinct_destination(self):
        (self.root/'original.zip').write_bytes(b'already present')
        with self.assertRaises(ValueError):
            self.make('original.zip')
        self.assertEqual((self.root/'original.zip').read_bytes(),b'already present')

    def test_private_review_joins_verified_campaign_and_originals(self):
        jobs={'jobs':[{'id':'one','operation':'sum'},{'id':'two','operation':'mean'}]}
        raw=json.dumps(jobs).encode()
        (self.inputs/'series.json').write_bytes(raw)
        self.rows[0]['sha256']=digest(raw)
        kit=self.make('kit.zip')
        pin=kit['kit_sha256']
        roster=campaign(self.root/'kit.zip',pin,'inputs/series.json')
        self.assertEqual(roster,{'one':'sum','two':'mean'})
        with self.assertRaisesRegex(ValueError,'FROZEN_BYTES_DIFFER'):
            campaign(self.root/'kit.zip','b'*64,'inputs/series.json')
        sheet=template('pair',pin,roster)
        self.assertIsNone(compare(self.root,sheet,pin,roster)['material_agreement'])

        def retain(name,data):
            (self.root/name).write_bytes(data)
            return dict(path=name,sha256=digest(data))

        def mark(doc,status):
            for row in doc['findings'].values():
                for item in row.values():
                    item.update(status=status,finding='Synthetic evidence at retained field.')

        for arm in ('A','B'):
            grade=template(arm,pin,roster)
            grade['original']=retain(arm+'.txt',b'identical answer')
            grade['receipt']=retain(arm+'-receipt.txt',('actual capture '+arm).encode())
            mark(grade,'pass')
            sheet['grade_files'][arm]=retain(arm+'.json',json.dumps(grade).encode())
            if arm=='A':
                self.assertEqual(compare(self.root,sheet,pin,roster)['observed_arms'],['A'])
        with self.assertRaisesRegex(ValueError,'RECORD_A_STATUS'):
            compare(self.root,sheet,pin,roster)
        mark(sheet,'agree')
        self.assertTrue(compare(self.root,sheet,pin,roster)['material_agreement'])
        sheet['findings']['one']['decision']['status']='disagree'
        self.assertFalse(compare(self.root,sheet,pin,roster)['material_agreement'])
        del sheet['findings']['two']
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_JOB_COVERAGE'):
            compare(self.root,sheet,pin,roster)
        (self.root/'B.txt').write_bytes(b'modified original')
        with self.assertRaisesRegex(ValueError,'FROZEN_BYTES_DIFFER'):
            compare(self.root,sheet,pin,roster)

    def test_prepare_delivers_two_physical_outputs_with_no_answers(self):
        raw = b'{"jobs":[{"id":"inventory","operation":"count"},{"id":"accrual","operation":"sum"}]}'
        (self.inputs/'series.json').write_bytes(raw)
        self.rows[0]['sha256'] = digest(raw)
        common = self.root/'participant inputs.zip'
        private = self.root/'coordinator only.zip'
        kit = self.make(common.name)
        tool = Path(__file__).resolve().parents[1]/'scripts/blind_evaluation.py'
        run = subprocess.run([sys.executable,'-B',str(tool),'prepare',str(common),kit['kit_sha256'],
                              'inputs/series.json',str(private)], capture_output=True, text=True, check=True)
        result = json.loads(run.stdout)
        self.assertEqual(result['kit_sha256'], digest(common.read_bytes()))
        self.assertEqual(result['private_worksheets_sha256'], digest(private.read_bytes()))
        self.assertEqual(result['observed_arms'], [])
        self.assertEqual(result['pair_status'], 'UNEVALUATED')
        with zipfile.ZipFile(private) as coordinator, zipfile.ZipFile(common) as participant:
            self.assertEqual(set(coordinator.namelist()), {'A.json','B.json','pair.json','COORDINATOR.txt'})
            self.assertFalse(set(coordinator.namelist()) & set(participant.namelist()))
            self.assertEqual(participant.read('inputs/series.json'), raw)
            for arm in ('A','B','pair'):
                sheet = json.loads(coordinator.read(arm+'.json'))
                self.assertEqual(sheet['kit_sha256'], kit['kit_sha256'])
                self.assertEqual(sheet['jobs'], {'inventory':'count','accrual':'sum'})
                for row in sheet['findings'].values():
                    self.assertEqual(set(row), set(DIMENSIONS))
                    self.assertTrue(all(item == {'status':None,'finding':None} for item in row.values()))
                if arm=='pair':
                    self.assertEqual(sheet['grade_files'],{'A':None,'B':None})
                else:
                    self.assertIsNone(sheet['original'])
                    self.assertIsNone(sheet['receipt'])
        with self.assertRaisesRegex(ValueError, 'SEPARATE_PRIVATE_OUTPUT_REQUIRED'):
            prepare(common,kit['kit_sha256'],'inputs/series.json',common)
        self.assertEqual(digest(common.read_bytes()), kit['kit_sha256'])

    def test_reference_output_or_incomplete_skill_is_not_a_delivery(self):
        replay = self.root/'result.json'
        replay.write_bytes(b'{"status":"REPLAY_MATCH"}')
        output = self.root/'private.zip'
        with self.assertRaisesRegex(ValueError, 'COMMON_INPUT_KIT_ZIP_REQUIRED'):
            prepare(replay,digest(replay.read_bytes()),'inputs/jobs.json',output)
        incomplete = self.root/'incomplete.zip'
        members = {'skill/PACKAGE-MANIFEST.json':self.manifest, 'inputs/jobs.json':b'{"jobs":[]}'}
        with zipfile.ZipFile(incomplete,'w') as archive:
            for name, value in members.items():
                archive.writestr(name,value)
            archive.writestr('KIT-HASHES.json', json.dumps({k:digest(v) for k,v in members.items()}))
        with self.assertRaisesRegex(ValueError, 'COMMON_SKILL_MEMBERSHIP_DIFFERS'):
            prepare(incomplete,digest(incomplete.read_bytes()),'inputs/jobs.json',output)
        self.assertFalse(output.exists())


if __name__=='__main__':
    unittest.main()
