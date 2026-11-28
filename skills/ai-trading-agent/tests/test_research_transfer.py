import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from research_transfer import build, verify


class ResearchTransferTests(unittest.TestCase):
    def setUp(self):
        parent=Path(os.environ.get('RESEARCH_TEST_ROOT',tempfile.gettempdir()))
        self.root=(parent/('research-transfer-'+uuid4().hex)).resolve()
        self.root.mkdir()
        self.addCleanup(shutil.rmtree,self.root)
        (self.root/'open.txt').write_text('permitted historical facts')
        (self.root/'private.txt').write_text('unrelated private research')
        self.when='2025-01-20T16:00:00+00:00'
        self.catalog=dict(run_id='archive',hold='one session',universe='example',
                          as_of=self.when,artifacts=[dict(path='open.txt',kind='result',as_of=self.when)])
        self.output=self.root/'research.zip'

    def make(self,prompt=None):
        return build(self.root,self.catalog,'Read open.txt and compare the observed facts.',self.output,prompt)

    def test_recipient_checks_real_archive_with_missing_original(self):
        result=self.make()
        self.assertEqual(result,verify(self.output,result['sha256']))
        self.assertIsNone(result['historical_prompt'])
        self.assertFalse(result['replay_executed'])
        with ZipFile(self.output) as z:
            self.assertEqual(set(z.namelist()),{'artifacts/open.txt','RESEARCH-MANIFEST.json','RECIPIENT.md','HASHES.json'})
            self.assertIn(b'Read open.txt',z.read('RECIPIENT.md'))
            self.assertEqual(json.loads(z.read('RESEARCH-MANIFEST.json'))['artifacts'][0]['kind'],'result')
        self.output.write_bytes(self.output.read_bytes()+b'changed')
        with self.assertRaisesRegex(ValueError,'ARCHIVE_DIGEST'):
            verify(self.output,result['sha256'])

    def test_original_prompt_must_be_in_reviewed_sources(self):
        with self.assertRaisesRegex(ValueError,'actual artifact'):
            self.make('private.txt')
        self.assertFalse(self.output.exists())
        (self.root/'request.txt').write_text('An actual historical request')
        self.catalog['artifacts'].append(dict(path='request.txt',kind='mandate',as_of=self.when))
        self.assertEqual(self.make('request.txt')['historical_prompt'],'request.txt')

    def test_stale_source_pin_and_unsafe_names(self):
        self.catalog['artifacts'][0]['sha256']='b'*64
        with self.assertRaisesRegex(ValueError,'Catalog artifact changed'):
            self.make()
        self.catalog['artifacts'][0]['path']='../unapproved'
        with self.assertRaisesRegex(ValueError,'PORTABLE_NAME'):
            self.make()
        self.assertFalse(self.output.exists())

    def test_recipient_verifies_moved_archive_and_distinct_prompt_roles(self):
        tool = Path(__file__).resolve().parents[1]/'scripts/research_transfer.py'
        current = 'Prepare a portable copy of the supplied research.'
        (self.root/'transfer.txt').write_text(current)
        self.catalog['artifacts'].append(dict(path='transfer.txt',kind='mandate',as_of=self.when))
        catalog = self.root/'catalog.json'
        catalog.write_text(json.dumps(self.catalog))
        guide = self.root/'steps.md'
        guide.write_text('From the extracted root, inspect artifacts/open.txt. Replay requires the original tool.')
        command = [sys.executable,'-B',str(tool),'build',str(self.root),str(catalog),str(guide),str(self.output),
                   '--handoff-request','transfer.txt']
        result = json.loads(subprocess.check_output(command))
        self.assertEqual(result['archive'],str(self.output))
        self.assertEqual(result['handoff_request'],'transfer.txt')
        self.assertIsNone(result['historical_prompt'])
        self.assertEqual(result['historical_prompt_status'],'NOT_SUPPLIED')
        receiver = self.root/'receiver'
        receiver.mkdir()
        delivered = receiver/'permitted files.zip'
        shutil.copyfile(self.output,delivered)
        received = json.loads(subprocess.check_output([sys.executable,'-B',str(tool),'verify',str(delivered),
                                                      '--sha256',result['sha256']]))
        self.assertEqual(received,dict(result,archive=str(delivered)))
        with ZipFile(delivered) as archive:
            self.assertEqual(archive.read('artifacts/transfer.txt').decode(),current)
            self.assertEqual(archive.read('artifacts/open.txt'),(self.root/'open.txt').read_bytes())
            self.assertNotIn('artifacts/private.txt',archive.namelist())
            self.assertNotIn(str(self.root).encode(),archive.read('RECIPIENT.md'))
            self.assertIn(b'Historical research prompt: not supplied',archive.read('RECIPIENT.md'))
            inventory=json.loads(archive.read('HASHES.json'))
            self.assertEqual(set(inventory), set(archive.namelist())-{'HASHES.json'})
            self.assertTrue(all(hashlib.sha256(archive.read(n)).hexdigest()==h for n,h in inventory.items()))

    def test_only_catalogued_current_request_can_be_bound(self):
        with self.assertRaisesRegex(ValueError,'actual reviewed artifact'):
            build(self.root,self.catalog,'Check open.txt.',self.output,handoff_request='private.txt')
        self.assertFalse(self.output.exists())
        for filename in ('transfer.txt','original.txt'):
            (self.root/filename).write_text(filename)
            self.catalog['artifacts'].append(dict(path=filename,kind='mandate',as_of=self.when))
        receipt=build(self.root,self.catalog,'Check open.txt.',self.output,
                      historical_prompt='original.txt',handoff_request='transfer.txt')
        self.assertEqual(receipt['historical_prompt_status'],'SUPPLIED')
        self.assertEqual(receipt['historical_prompt'],'original.txt')
        self.assertEqual(receipt['handoff_request'],'transfer.txt')


if __name__=='__main__':
    unittest.main()
