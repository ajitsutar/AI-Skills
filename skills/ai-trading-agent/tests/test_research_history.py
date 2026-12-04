"""Historical membership, revisions, source outcomes and transactional replay through the installed CLI."""
import concurrent.futures
from contextlib import closing
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ResearchHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.store = self.directory/'history.sqlite'
        self.captures = json.loads((ROOT/'examples/research-history-captures.json').read_text())
        self.query = json.loads((ROOT/'examples/research-history-query.json').read_text())

    def write(self, name, data):
        path = self.directory/name
        path.write_text(json.dumps(data), encoding='utf-8')
        return path

    def run_cli(self, command, *args, rc=0):
        proc = subprocess.run([sys.executable, '-B', '-S', str(ROOT/'scripts/research_history.py'),
                               command, str(self.store), *map(str, args)],
                              cwd=self.directory, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, rc, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def load(self, data=None):
        return self.run_cli('ingest', self.write('input.json', self.captures if data is None else data))

    def query_at(self, data=None):
        return self.run_cli('as-of', self.write('query.json', self.query if data is None else data))

    def test_historical_delisting_and_restatement_have_separate_effective_and_available_clocks(self):
        self.load()
        prior = self.query_at()
        self.assertEqual(prior['active_members'], ['SEC-A','SEC-B'])
        self.assertEqual([obs['row']['value'] for obs in prior['observations']], [2.25,.75])
        self.assertEqual(prior['missing_observations'][0]['instrument_id'], 'SEC-B')
        self.assertEqual(prior['coverage'], 'INCOMPLETE')
        self.assertIn('denied', [a['outcome'] for a in prior['source_attempts']])
        after = copy.deepcopy(self.query)
        after['as_of'] = '2024-05-15T00:00:00Z'
        # Effective day unchanged. By May 15 the retrospective delisting is known.
        after['membership']['expected_active_ids'] = ['SEC-A']
        after['observations'] = after['observations'][:1]
        later = self.query_at(after)
        self.assertEqual(later['coverage'], 'MATCHED_DECLARED_SCOPE')
        self.assertEqual(later['active_members'], ['SEC-A'])
        self.assertEqual(later['membership_events'][1]['row']['state'], 'delisted')
        self.assertEqual(later['observations'][0]['row']['value'], 1.8)
        self.assertEqual(later['observations'][1]['row']['value'], .75)
        self.assertEqual(later['observations'][0]['pointer'],'/captures/4/observations/0')
        earlier_effective = copy.deepcopy(after)
        earlier_effective['membership']['on'] = '2024-05-03T19:59:59.999999Z'
        self.assertIn('SEC-B', self.query_at(earlier_effective)['active_members'])
        # Unexpected active issuers remain visible versus the independently specified roster.
        self.assertEqual(self.query_at(earlier_effective)['unexpected_active_members'], ['SEC-B'])

    def test_offset_subsecond_cutoff_and_later_retrieval_basis(self):
        cap=self.captures['captures'][1]
        cap['retrieved_at']='2024-04-20T00:00:00Z'
        cap['observations'][0]['available_at']='2024-04-19T16:15:00.000001-04:00'
        self.load()
        self.query['as_of']=self.query['membership']['on']='2024-04-19T20:15:00Z'
        initial=self.query_at()
        self.assertEqual([d['row']['instrument_id'] for d in initial['observations']],['SEC-B'])
        self.query['as_of']='2024-04-19T20:15:00.000001Z'
        later=self.query_at()
        self.assertEqual(len(later['observations']),2)
        self.assertEqual(next(s for s in later['source_attempts'] if s['scope']==cap['scope'])['outcome'],
                         'NO_CAPTURE_AT_CUTOFF')
        self.assertTrue(all(item['retrieved_at'] > later['as_of'] for item in later['observations']))

    def test_externally_requested_missing_capped_empty_denied_and_gap(self):
        captures=self.captures['captures']
        zero=copy.deepcopy(captures[2])
        for state in ['capped','empty','gap']:
            capture=dict(zero,capture_id='attempt-'+state,scope='field-'+state,outcome=state)
            captures.append(capture)
            self.query['observations'].append(dict(self.query['observations'][-1],scope=capture['scope']))
        self.query['observations'].append(dict(self.query['observations'][-1],scope='never-attempted'))
        self.load()
        result=self.query_at()
        self.assertEqual(len(result['missing_observations']),5)
        self.assertEqual({r['outcome'] for r in result['source_attempts']},
                         {'complete','capped','denied','empty','gap','NO_CAPTURE_AT_CUTOFF'})
        self.query['membership']['expected_active_ids'].append('SEC-C')
        self.assertEqual(self.query_at()['missing_expected_members'],['SEC-C'])

    def test_empty_expected_roster_cannot_certify_an_unknown_universe(self):
        self.load()
        self.query['membership'].update(universe_id='UNRELATED',expected_active_ids=[])
        self.query['observations']=[]
        result=self.query_at()
        self.assertEqual(result['active_members'],[])
        self.assertEqual(result['membership_evidence'],'NO_ELIGIBLE_EVENTS')
        self.assertEqual(result['coverage'],'INCOMPLETE')

    def test_whole_import_rolls_back_on_conflict_and_retry_is_idempotent(self):
        self.load()
        before=self.query_at()
        self.assertEqual(self.load()['status'],'ALREADY_IMPORTED')
        candidate=copy.deepcopy(self.captures['captures'][2])
        candidate.update(capture_id='new-attempt',retrieved_at='2024-05-01T00:00:00Z')
        conflict=copy.deepcopy(self.captures['captures'][1])
        conflict.update(capture_id='new-filing',retrieved_at='2024-05-01T00:00:00Z')
        conflict['observations'][0]['value']=99
        source={'schema_version':1,'captures':[candidate,conflict]}
        failure=self.run_cli('ingest',self.write('conflict.json',source),rc=2)
        self.assertIn('REVISION_ID_CONFLICT',failure['reason'])
        self.assertEqual(self.query_at(),before)
        conflict['observations'][0]['revision_id']='different'
        self.assertIn('AMBIGUOUS_REVISION_AVAILABILITY',
            self.run_cli('ingest',self.write('ambiguous.json',source),rc=2)['reason'])
        with closing(sqlite3.connect(self.store)) as db, db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM imports').fetchone()[0],1)

    def test_concurrent_duplicate_ingest_and_replay_after_late_append(self):
        path=self.write('batch.json',self.captures)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:self.run_cli('ingest',path),range(2)))
        self.assertEqual(sorted(r['status'] for r in results),['ALREADY_IMPORTED','IMPORTED'])
        original=self.query_at()
        receipt=self.write('receipt.json',original)
        cap=copy.deepcopy(self.captures['captures'][1])
        cap.update(capture_id='new-supported-vintage',retrieved_at='2024-06-03T21:00:00Z')
        cap['observations']=cap['observations'][:1]
        cap['observations'][0].update(revision_id='before-decision',available_at='2024-05-01T09:00:00Z',value=8)
        self.load({'schema_version':1,'captures':[cap]})
        self.assertEqual(self.query_at()['observations'][0]['row']['value'],8)
        verify=self.run_cli('verify',self.directory/'query.json',receipt)
        self.assertEqual(verify['status'],'REPLAY_MATCH')
        self.assertEqual(verify['retained_imports_rebuilt'],1)
        self.assertEqual(self.run_cli('as-of',self.directory/'query.json','--through',1,
                         '--expected-prefix-sha256',original['store_prefix']['sha256']),original)
        edited=copy.deepcopy(original); edited['observations'][0]['row']['value']=8
        self.assertIn('REPLAY_MISMATCH',self.run_cli('verify',self.directory/'query.json',
                      self.write('altered.json',edited),rc=2)['reason'])
        with closing(sqlite3.connect(self.store)) as db, db:
            db.execute('UPDATE imports SET raw=? WHERE seq=1',(b'{}',))
        self.assertIn('RETAINED_INPUT_HASH_MISMATCH',self.run_cli('verify',self.directory/'query.json',receipt,rc=2)['reason'])

    def test_rejects_ambiguous_provenance_identity_and_foreign_database(self):
        bad=copy.deepcopy(self.captures)
        bad['captures'][1]['availability_basis']='first_observed'
        bad['captures'][1]['retrieved_at']='2024-04-20T00:00:00Z'
        self.assertIn('FIRST_OBSERVED',self.run_cli('ingest',self.write('bad.json',bad),rc=2)['reason'])
        self.load()
        other=copy.deepcopy(self.captures['captures'][3])
        other['capture_id']='other'
        other['retrieved_at']='2024-05-07T00:00:00Z'
        other['memberships'][0]['issuer_id']='UNRELATED'
        self.assertIn('PERMANENT_IDENTITY_CHANGED',self.run_cli('ingest',self.write('bad.json',
                    {'schema_version':1,'captures':[other]}),rc=2)['reason'])
        self.store=self.directory/'foreign.sqlite'
        with closing(sqlite3.connect(self.store)) as db, db:
            db.execute('CREATE TABLE preexisting (id INTEGER)')
        self.assertIn('UNRECOGNIZED_STORE',self.run_cli('ingest',self.directory/'input.json',rc=2)['reason'])
        with closing(sqlite3.connect(self.store)) as db, db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(),[('preexisting',)])


if __name__=='__main__':
    unittest.main()
