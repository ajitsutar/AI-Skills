"""Exercise the cutoff, scope and archive semantics through the public filing checker."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from filing_visibility import audit

A = '0000000777-19-000001'
B = '0000000777-19-000002'
C = '0000000777-19-000003'
OTHER = '0000000777-19-000099'
CUTOFF = '2019-05-16T14:00:00Z'


class FilingVisibilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'inputs with spaces'
        shutil.copytree(ROOT / 'examples/filing-visibility', self.root)
        self.doc = json.loads((self.root / 'manifest.json').read_bytes())

    def put(self, ref, payload):
        raw = payload.encode('utf-8') if isinstance(payload, str) else json.dumps(payload).encode('utf-8')
        (self.root / ref['path']).write_bytes(raw)
        ref['sha256'] = hashlib.sha256(raw).hexdigest()

    def witness(self, idx, **updates):
        ref = self.doc['snapshots'][idx]['witness']
        data = json.loads((self.root / ref['path']).read_bytes())
        self.put(ref, {**data, **updates})

    def feed(self, idx, lines):
        snapshot = self.doc['snapshots'][idx]
        self.put(snapshot['observations'], 'accession,source,detected_utc\n' + '\n'.join(lines) + '\n')
        self.witness(idx, snapshot_sha256=snapshot['observations']['sha256'])

    def replay(self):
        return audit(json.dumps(self.doc).encode(), self.root)

    def cli(self):
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps(self.doc), encoding='utf-8')
        proc = subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/filing_visibility.py'),
                               str(manifest), '--source-root', str(self.root)],
                              cwd=self.root.parent, capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout)

    def test_example_and_deterministic_cli(self):
        code, result = self.cli()
        self.assertEqual(code, 0)
        self.assertEqual(result, self.replay())
        self.assertEqual(result['scoped_accessions'], 4)
        self.assertEqual([r['visibility'] for r in result['rows']],
                         ['witnessed_by_cutoff', 'precutoff_detection_witnessed_later', 'only_after_cutoff', 'no_detection'])
        self.assertEqual(result['acceptance_counts'], {'by_cutoff': 2, 'after_cutoff': 1, 'unknown': 1})

    def test_multiple_channels_duplicates_scope_and_clocks(self):
        self.feed(0, [f'{A.replace("-", "")},Rss,2019-05-16T09:00:00-05:00',
                      f'{A},Rss,{CUTOFF}', f'{A},Efts,2019-05-16T13:00:00.000001Z',
                      f'{OTHER},Rss,{CUTOFF}', f'{C},anticipate,2019-05-16T13:00:00Z'])
        self.witness(0, observed_at='2019-05-16T07:00:00-07:00')
        result = self.replay()
        row = result['rows'][0]
        self.assertEqual(row['accession'], A)
        self.assertEqual(row['visibility'], 'witnessed_by_cutoff')
        self.assertEqual(row['first_detection_utc'], '2019-05-16T13:00:00.000001Z')
        self.assertEqual(result['snapshots'][0]['row_counts'],
                         {'input_rows': 5, 'scoped_distinct': 2, 'outside_inventory': 1,
                          'scoped_duplicates': 1, 'other_channel': 1})
        self.assertEqual(sum(result['visibility_counts'].values()), result['scoped_accessions'])

    def test_earlier_unconfirmed_detection_does_not_get_a_witness_by_association(self):
        self.feed(0, [f'{A},Rss,2019-05-16T12:04:00Z'])
        self.feed(1, [f'{A},Efts,2019-05-16T12:03:59.999999Z', f'{B},Efts,{CUTOFF}'])
        self.witness(1, basis='publisher_timestamp', observed_at='2019-05-16T12:00:00Z')
        first, second = self.replay()['rows'][:2]
        self.assertEqual(first['first_detection_utc'], '2019-05-16T12:03:59.999999Z')
        self.assertEqual(first['first_detection_in_precutoff_witnessed_archive_utc'], '2019-05-16T12:04:00Z')
        self.assertEqual(second['visibility'], 'precutoff_detection_archive_unconfirmed')
        self.doc['snapshots'][1]['witness'] = None
        self.assertEqual(self.replay()['rows'][1]['visibility'], 'precutoff_detection_archive_unconfirmed')

    def test_missing_acceptance_and_missing_detection_time(self):
        self.put(self.doc['inventory'], f'accession,accepted_utc\n{A},\n{B},\n{C},\n')
        self.feed(1, [f'{B},Rss,', f'{B},Efts,2019-05-16T16:00:00Z'])
        result = self.replay()
        self.assertEqual(result['acceptance_counts']['unknown'], 3)
        self.assertEqual([r['visibility'] for r in result['rows']],
                         ['witnessed_by_cutoff', 'unknown_detection_time', 'no_detection'])

    def test_earlier_acceptance_and_snapshot_conflicts_are_explicit(self):
        self.feed(0, [f'{A},Rss,2019-05-16T11:59:59.999999Z',
                      f'{A},Efts,2019-05-16T12:05:00.000001Z'])
        row = self.replay()['rows'][0]
        self.assertEqual(row['visibility'], 'clock_conflict')
        self.assertEqual(row['clock_issues'], ['DETECTION_POSTDATES_ARCHIVE_OBSERVATION', 'DETECTION_PRECEDES_ACCEPTANCE'])

    def test_hash_and_witness_bindings(self):
        ref = self.doc['snapshots'][0]['observations']
        (self.root / ref['path']).write_bytes(b'changed')
        code, result = self.cli()
        self.assertEqual((code, result['status']), (2, 'REJECTED'))
        self.assertIn('SOURCE_SHA256_MISMATCH', result['reason'])
        self.put(ref, 'accession,source,detected_utc\n')
        with self.assertRaisesRegex(ValueError, 'WITNESS_SNAPSHOT_MISMATCH'):
            self.replay()

    def test_malformed_identifiers_credit_and_timezones(self):
        for value in (A + ' ', A.replace('-', '')[1:], '７' * 18):
            with self.subTest(value=value):
                self.put(self.doc['inventory'], f'accession,accepted_utc\n{value},\n')
                with self.assertRaisesRegex(ValueError, 'INVALID_SEC_ACCESSION'):
                    self.replay()
        self.put(self.doc['inventory'], f'accession,accepted_utc\n{A},\n{A.replace("-", "")},{CUTOFF}\n')
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_INVENTORY_ACCESSION'):
            self.replay()
        for clock in ('2019-05-16', '2019-05-16T12:00:00', '2019-05-16T12:00:00-00:00'):
            with self.subTest(clock=clock):
                self.put(self.doc['inventory'], f'accession,accepted_utc\n{A},{clock}\n')
                with self.assertRaisesRegex(ValueError, 'timestamp'):
                    self.replay()

    def test_invalid_rows_duplicate_ids_and_traversal(self):
        self.doc['snapshots'][1]['id'] = self.doc['snapshots'][0]['id']
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_SNAPSHOT_ID'):
            self.replay()
        self.doc['snapshots'] = []
        self.put(self.doc['inventory'], f'accession,accepted_utc\n{A}\n')
        with self.assertRaisesRegex(ValueError, 'CSV_ROW_WIDTH'):
            self.replay()
        self.put(self.doc['inventory'], 'accession,accepted_utc,accession\n')
        with self.assertRaisesRegex(ValueError, 'INVALID_CSV_COLUMNS'):
            self.replay()
        self.doc['inventory']['path'] = '../inventory.csv'
        with self.assertRaisesRegex(ValueError, 'INVALID_LOGICAL_ARTIFACT_NAME'):
            self.replay()

    def test_empty_population_and_no_snapshots(self):
        self.doc['snapshots'] = []
        self.assertEqual(self.replay()['visibility_counts']['no_detection'], 4)
        self.put(self.doc['inventory'], 'accession,accepted_utc\n')
        result = self.replay()
        self.assertEqual(result['scoped_accessions'], 0)
        self.assertEqual(sum(result['visibility_counts'].values()), 0)

    def test_optional_parquet_missing_dependency_is_actionable(self):
        self.doc['snapshots'][0]['format'] = 'datamule_parquet'
        code, result = self.cli()
        self.assertEqual(code, 2)
        self.assertIn('REQUIRES_PYARROW', result['reason'])

    def test_optional_native_parquet_format(self):
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest('Optional PyArrow unavailable')
        snapshot = self.doc['snapshots'][0]
        refs = snapshot['observations']
        path = self.root / 'native.parquet'
        table = pa.table({'accession': [A.replace('-', '').lstrip('0')], 'source': ['Efts'], 'detected_time': [1558008000]})
        pq.write_table(table, path)
        refs.update(path=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        self.witness(0, snapshot_sha256=refs['sha256'])
        snapshot['format'] = 'datamule_parquet'
        row = self.replay()['rows'][0]
        self.assertEqual((row['accession'], row['visibility'], row['first_detection_utc']),
                         (A, 'witnessed_by_cutoff', '2019-05-16T12:00:00Z'))


if __name__ == '__main__':
    unittest.main()
