"""Validate exact query and response provenance, coverage failures and SEC mirror keys."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from sec_mirror_coverage import sql


class SecMirrorCoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.manifest = json.loads((ROOT/'examples/sec-mirror-coverage.json').read_bytes())
        shutil.copytree(ROOT/'examples/sec-mirror-responses', self.root/'source')
        self.scope = self.manifest['expected_scopes'][0]
        self.capture = self.manifest['captures'][self.scope['id']]

    def check(self, status, reason=None):
        request = self.root/'request.json'
        request.write_text(json.dumps(self.manifest), encoding='utf-8')
        proc = subprocess.run([sys.executable, '-B', '-S', str(ROOT/'scripts/sec_mirror_coverage.py'),
            str(request), '--source-root', str(self.root/'source')], capture_output=True, text=True, cwd=self.root)
        result = json.loads(proc.stdout)
        self.assertEqual(result['status'], status, result)
        self.assertEqual(proc.returncode, 0 if status == 'MATCHED_REQUESTED_MIRROR_SCOPES' else 2)
        if reason:
            self.assertIn(reason, result.get('reason') or result['scopes'][0]['issues'])
        return result

    def mutate(self, ref, change):
        path = self.root/'source'/ref['path']
        doc = json.loads(path.read_bytes())
        change(doc)
        raw = json.dumps(doc).encode('utf-8')
        path.write_bytes(raw)
        ref['sha256'] = hashlib.sha256(raw).hexdigest()

    def test_native_complete_requires_scoped_boundary_and_primary_limits(self):
        result = self.check('MATCHED_REQUESTED_MIRROR_SCOPES')
        scope = result['scopes'][0]
        self.assertEqual((scope['count'], scope['accepted_rows']), (3,3))
        self.assertEqual(scope['pages'][1]['after'], scope['pages'][0]['last'])
        self.assertFalse(result['primary_edgar_population_verified'])
        self.assertFalse(result['source_authenticity_verified'])
        self.assertFalse(result['historical_availability_verified'])

    def test_rowlimit_with_rows_and_silent_truncation(self):
        ref = self.capture['pages'][-1]
        self.mutate(ref, lambda d: d.update(query_execution_status='RowLimit'))
        result = self.check('INCOMPLETE_MIRROR_COVERAGE','PAGE_SOURCE_LIMIT_OR_ERROR')
        self.assertEqual(result['scopes'][0]['accepted_rows'],2)
        self.assertEqual(result['scopes'][0]['native_errors'][0]['status'],'RowLimit')
        self.capture['pages'].pop()
        self.check('INCOMPLETE_MIRROR_COVERAGE','COUNT_MISMATCH')

    def test_count_boundary_and_unordered_duplicate_keys(self):
        self.mutate(self.capture['count'], lambda d:d['rows'][0].update(first_key='0000000000-24-000001'))
        self.check('INCOMPLETE_MIRROR_COVERAGE','KEY_BOUNDARY_MISMATCH')
        self.mutate(self.capture['pages'][0],lambda d:d['rows'].reverse())
        self.check('REJECTED_EVIDENCE','PAGE_KEYS_NOT_STRICTLY_INCREASING')
        self.mutate(self.capture['pages'][0],lambda d:d['rows'].__setitem__(1,copy.deepcopy(d['rows'][0])))
        self.check('REJECTED_EVIDENCE','PAGE_KEYS_NOT_STRICTLY_INCREASING')
        self.mutate(self.capture['count'],lambda d:d['rows'][0].update(unique_keys='2'))
        self.check('REJECTED_EVIDENCE','COUNT_DOES_NOT_ESTABLISH_UNIQUE_NONNULL_KEY')

    def test_exact_bytes_scope_cursor_and_commit(self):
        ref = self.capture['pages'][1]
        original = (self.root/'source'/ref['path']).read_bytes()
        for key, change, error in [('commit_ref','main','RESPONSE_REPOSITORY_OR_REVISION_MISMATCH'),
            ('repository_owner','other','RESPONSE_REPOSITORY_OR_REVISION_MISMATCH'),
            ('sql_query',json.loads(original)['sql_query'].replace(' > ', ' >= '),'RETAINED_QUERY_MISMATCH')]:
            with self.subTest(field=key):
                (self.root/'source'/ref['path']).write_bytes(original)
                self.mutate(ref,lambda d:d.update({key:change}))
                self.check('REJECTED_EVIDENCE',error)
        (self.root/'source'/ref['path']).write_bytes(original)
        self.mutate(ref,lambda d:d['rows'][0].update(form='10-Q'))
        self.check('REJECTED_EVIDENCE','ROW_OUTSIDE_FILTER_SCOPE')
        (self.root/'source'/ref['path']).write_bytes(original)
        self.check('REJECTED_EVIDENCE','RESPONSE_HASH_MISMATCH')

    def test_unattempted_scope_preserved_and_count_alone_insufficient(self):
        self.manifest['expected_scopes'].append(dict(self.scope,id='other-filings',equals={'form':'10-Q'}))
        result = self.check('INCOMPLETE_MIRROR_COVERAGE')
        self.assertEqual(result['scopes'][0]['status'],'MATCHED_MIRROR_SCOPE')
        self.assertEqual(result['scopes'][1]['issues'],['NO_INDEPENDENT_COUNT','NO_PAGE_CAPTURE'])
        self.capture['pages']=[]
        self.check('INCOMPLETE_MIRROR_COVERAGE','NO_PAGE_CAPTURE')
        self.manifest['revision']='main'
        self.check('REJECTED_EVIDENCE','IMMUTABLE_DOLT_REVISION_REQUIRED')

    def test_numeric_facts_keyset_queries_execute_against_sqlite_including_empty(self):
        con = sqlite3.connect(':memory:')
        self.addCleanup(con.close)
        con.row_factory = sqlite3.Row
        con.execute('CREATE TABLE num(adsh TEXT, tag TEXT, value TEXT)')
        acc = '0000000001-24-000001'
        for key in (2,7,11):
            con.execute('INSERT INTO num(rowid,adsh,tag,value) VALUES (?,?,?,?)',(key,acc,'Sales','20'))
        con.execute('INSERT INTO num(rowid,adsh,tag,value) VALUES (?,?,?,?)',(20,acc,'Other','1'))
        def build(label,tag):
            scope={'id':label,'table':'num','columns':['mirror_rowid','adsh','tag','value'],'equals':{'adsh':acc,'tag':tag}}
            cap={'count':None,'pages':[]}
            def fetch(statement, filename):
                cur=con.execute(statement)
                rows=[{k:str(v) if v is not None else None for k,v in dict(r).items()} for r in cur]
                body={'repository_owner':self.manifest['owner'],'repository_name':self.manifest['repository'],
                    'commit_ref':self.manifest['revision'],'sql_query':statement,'query_execution_status':'Success',
                    'query_execution_message':'','schema':[{'columnName':x[0],'columnType':''} for x in cur.description],
                    'rows':rows}
                raw=json.dumps(body).encode('utf-8')
                (self.root/'source'/filename).write_bytes(raw)
                return {'path':filename,'sha256':hashlib.sha256(raw).hexdigest()},rows
            cap['count'],_=fetch(sql(scope,2,count=True),label+'-count.json')
            after=None
            for page in range(2):
                ref,rows=fetch(sql(scope,2,after=after),label+str(page)+'.json')
                cap['pages'].append(ref)
                if len(rows)<2:
                    break
                after=int(rows[-1]['mirror_rowid'])
            return scope,cap
        scopes=[build('sales','Sales'),build('empty','NoSuchTag')]
        self.manifest['expected_scopes']=[s for s,_ in scopes]
        self.manifest['captures']={s['id']:c for s,c in scopes}
        result=self.check('MATCHED_REQUESTED_MIRROR_SCOPES')
        self.assertEqual([r['count'] for r in result['scopes']],[3,0])
        self.assertEqual([r['observed_last_key'] for r in result['scopes']],[11,None])
        self.manifest['captures']['empty']['pages']=[]
        result=self.check('INCOMPLETE_MIRROR_COVERAGE')
        self.assertIn('NO_PAGE_CAPTURE',result['scopes'][1]['issues'])


if __name__ == '__main__':
    unittest.main()
