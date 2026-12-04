"""Index supplied research captures and replay source-bound historical queries in SQLite."""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import point_in_time_data as pit
from quant_data_contracts import digest, require, text

APP_ID = 0x52485331
ROOT = Path(__file__).resolve().parents[1]
STATES = {'complete', 'partial', 'capped', 'denied', 'empty', 'gap'}
TABLES = (
    """CREATE TABLE imports (seq INTEGER PRIMARY KEY, sha TEXT NOT NULL UNIQUE, raw BLOB NOT NULL)""",
    """CREATE TABLE captures (
       id TEXT PRIMARY KEY, scope TEXT NOT NULL, clock TEXT NOT NULL, state TEXT NOT NULL,
       source TEXT NOT NULL, evidence TEXT NOT NULL, basis TEXT NOT NULL, hash TEXT NOT NULL,
       seq INTEGER NOT NULL REFERENCES imports, idx INTEGER NOT NULL, UNIQUE(scope,clock))""",
    """CREATE TABLE entries (
       scope TEXT NOT NULL, kind TEXT NOT NULL, subject TEXT NOT NULL, field TEXT NOT NULL,
       event TEXT NOT NULL, known TEXT NOT NULL, revision TEXT NOT NULL, convention TEXT NOT NULL,
       payload TEXT NOT NULL, capture TEXT NOT NULL REFERENCES captures, idx INTEGER NOT NULL,
       PRIMARY KEY(scope,kind,subject,field,event,revision), UNIQUE(scope,kind,subject,field,event,known))""",
    'CREATE INDEX member_history ON entries(scope,kind,field,subject,event,known)',
)


def wire(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))


def clock(value):
    # A fixed precision is essential when comparing whole and fractional seconds as SQLite text.
    return datetime.fromisoformat(pit.timestamp(value).replace('Z', '+00:00')).isoformat(timespec='microseconds')


def keys(value, names, label):
    require(type(value) is dict and set(value) == set(names.split()), 'INVALID_FIELDS:' + label)


def array(value, label):
    require(type(value) is list, 'ARRAY_REQUIRED:' + label)
    return value


def ids(value):
    values = [text(item, 'INSTRUMENT_ID') for item in array(value, 'instrument_ids')]
    require(len(values) == len(set(values)), 'DUPLICATE_EXPECTED_INSTRUMENT')
    return sorted(values)


def read(path):
    raw = Path(path).read_bytes()
    return raw, pit.strict_load(raw.decode('utf-8-sig'))


def connection(path, write):
    target = Path(path).resolve()
    require(not target.is_relative_to(ROOT), 'STORE_OUTSIDE_SKILL_REQUIRED')
    db = sqlite3.connect(target.as_uri() + ('?mode=rwc' if write else '?mode=ro'), uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        app = db.execute('PRAGMA application_id').fetchone()[0]
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if write and (app, version) == (0, 0) and not db.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
            for statement in TABLES:
                db.execute(statement)
            db.execute(f'PRAGMA application_id={APP_ID}')
            db.execute('PRAGMA user_version=1')
        else:
            require((app, version) == (APP_ID, 1), 'UNRECOGNIZED_STORE')
        return db
    except BaseException:
        db.close()
        raise


def add_entry(db, capture, kind, row, idx):
    scope, capture_id = capture['scope'], capture['capture_id']
    if kind == 'observation':
        value = pit.normalize({'schema_version': 1, 'dataset_id': scope, 'source': capture['source'],
                               'records': [row]})['records'][0]
        subject, field = value['instrument_id'], value['field']
        event = clock(value['event_at'])
        convention = wire([value[k] for k in ('asset_class', 'unit', 'currency')])
    else:
        keys(row, 'instrument_id issuer_id universe_id effective_at available_at revision_id state', 'membership')
        value = {k: text(v, 'MEMBERSHIP_' + k) for k, v in row.items()}
        for k in ('available_at', 'effective_at'):
            value[k] = pit.timestamp(value[k])
        require(value['state'] in {'member', 'removed', 'delisted'}, 'MEMBERSHIP_STATE')
        subject, field = value['instrument_id'], value['universe_id']
        event = clock(value['effective_at'])
        convention = value['issuer_id']
        previous = db.execute("SELECT convention FROM entries WHERE scope=? AND kind='membership' AND subject=? LIMIT 1",
                              (scope, subject)).fetchone()
        require(previous is None or previous[0] == convention, 'PERMANENT_IDENTITY_CHANGED')
    known = clock(value['available_at'])
    retrieved = clock(capture['retrieved_at'])
    require(known <= retrieved, 'ROW_AVAILABLE_AFTER_RETRIEVAL')
    if capture['availability_basis'] == 'first_observed':
        require(known == retrieved, 'FIRST_OBSERVED_CANNOT_BACKDATE')
    key = (scope, kind, subject, field, event)
    group = 'scope=? AND kind=? AND subject=? AND field=? AND event=?'
    invariant = db.execute('SELECT convention FROM entries WHERE ' + group + ' LIMIT 1', key).fetchone()
    require(invariant is None or invariant[0] == convention, 'REVISION_CONVENTION_CONFLICT')
    previous = db.execute('SELECT payload FROM entries WHERE ' + group + ' AND revision=?',
                          (*key, value['revision_id'])).fetchone()
    body = wire(value)
    if previous:
        require(previous[0] == body, 'REVISION_ID_CONFLICT')
        return
    require(not db.execute('SELECT 1 FROM entries WHERE ' + group + ' AND known=?', (*key, known)).fetchone(),
            'AMBIGUOUS_REVISION_AVAILABILITY')
    db.execute('INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?)',
               (*key, known, value['revision_id'], convention, body, capture_id, idx))


def ingest_bytes(store, raw):
    document = pit.strict_load(raw.decode('utf-8-sig'))
    keys(document, 'schema_version captures', 'input')
    require(type(document['schema_version']) is int and document['schema_version'] == 1, 'SCHEMA_VERSION')
    captures = array(document['captures'], 'captures')
    require(bool(captures), 'CAPTURES_REQUIRED')
    input_hash = hashlib.sha256(raw).hexdigest()
    added, repeated = [], []
    with closing(connection(store, True)) as db, db:
        seq = None
        for idx, cap in enumerate(captures):
            keys(cap, 'capture_id scope source retrieved_at availability_basis evidence outcome memberships observations',
                 'capture')
            cid = text(cap['capture_id'], 'CAPTURE_ID')
            existing = db.execute('SELECT hash FROM captures WHERE id=?', (cid,)).fetchone()
            if existing:
                require(existing[0] == digest(cap), 'CAPTURE_ID_CONFLICT')
                repeated.append(cid)
                continue
            scope = text(cap['scope'], 'SCOPE')
            retrieved = clock(cap['retrieved_at'])
            source = pit.normalize({'schema_version': 1, 'dataset_id': scope,
                                    'source': cap['source'], 'records': []})['source']
            prior = db.execute('SELECT source FROM captures WHERE scope=? LIMIT 1', (scope,)).fetchone()
            require(prior is None or json.loads(prior[0])['name'] == source['name'], 'SOURCE_CHANGED_WITHIN_SCOPE')
            require(not db.execute('SELECT 1 FROM captures WHERE scope=? AND clock=?', (scope, retrieved)).fetchone(),
                    'AMBIGUOUS_CAPTURE_CLOCK')
            require(cap['availability_basis'] in {'documented_publication', 'first_observed'}, 'AVAILABILITY_BASIS')
            evidence = text(cap['evidence'], 'SOURCE_EVIDENCE_REQUIRED')
            state = cap['outcome']
            require(state in STATES, 'SOURCE_OUTCOME')
            members = array(cap['memberships'], 'memberships')
            observations = array(cap['observations'], 'observations')
            require(state not in {'denied','empty','gap'} or not (members or observations), 'OUTCOME_CONFLICTS_WITH_ROWS')
            require(state != 'complete' or members or observations, 'USE_EMPTY_FOR_ZERO_ROWS')
            if seq is None:
                seq = db.execute('INSERT INTO imports(sha,raw) VALUES (?,?)', (input_hash,raw)).lastrowid
            db.execute('INSERT INTO captures VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (cid,scope,retrieved,state,wire(source),evidence,cap['availability_basis'],digest(cap),seq,idx))
            for kind, rows in (('membership', members), ('observation', observations)):
                for index, row in enumerate(rows):
                    add_entry(db, cap, kind, row, index)
            added.append(cid)
        return {'status':'IMPORTED' if added else 'ALREADY_IMPORTED','input_sha256':input_hash,
                'added_captures':added,'already_present':repeated}


SELECT_ROWS = """SELECT e.*, c.seq, c.idx AS capture_idx, c.clock AS retrieved, c.source, c.evidence, c.basis, i.sha FROM entries e
                 JOIN captures c ON e.capture=c.id JOIN imports i ON c.seq=i.seq"""


def sourced(record):
    section = 'observations' if record['kind'] == 'observation' else 'memberships'
    return {'row':json.loads(record['payload']), 'capture_id':record['capture'],
            'input_sha256':record['sha'],'pointer':f"/captures/{record['capture_idx']}/{section}/{record['idx']}",
            'retrieved_at':record['retrieved'], 'source':json.loads(record['source']),'availability_basis':record['basis'],'evidence':record['evidence']}


def snapshot(store, query_file, through=None, expected_prefix=None):
    raw, query = read(query_file)
    keys(query, 'schema_version as_of membership observations', 'query')
    require(type(query['schema_version']) is int and query['schema_version'] == 1, 'SCHEMA_VERSION')
    cutoff = clock(query['as_of'])
    m = query['membership']
    keys(m, 'scope universe_id on expected_active_ids', 'membership query')
    on = clock(m['on'])
    require(on <= cutoff, 'FUTURE_MEMBERSHIP_DATE')
    roster_scope, universe = text(m['scope'], 'ROSTER_SCOPE'), text(m['universe_id'], 'UNIVERSE_ID')
    expected = set(ids(m['expected_active_ids']))
    with closing(connection(store, False)) as db:
        max_seq = db.execute('SELECT COALESCE(MAX(seq),0) FROM imports').fetchone()[0]
        limit = max_seq if through is None else through
        require(type(limit) is int and 0 <= limit <= max_seq, 'UNKNOWN_STORE_PREFIX')
        hashes = [r[0] for r in db.execute('SELECT sha FROM imports WHERE seq<=? ORDER BY seq', (limit,))]
        prefix = digest(hashes)
        require(expected_prefix is None or expected_prefix == prefix, 'STORE_PREFIX_MISMATCH')
        # At a particular effective instant the latest available correction wins.
        # Across effective instants use the most recent event of that instrument.
        rows = db.execute(SELECT_ROWS + """ WHERE e.scope=? AND e.kind='membership' AND e.field=?
            AND e.event<=? AND e.known<=? AND c.seq<=? ORDER BY e.subject,e.event DESC,e.known DESC""",
            (roster_scope, universe, on, cutoff, limit))
        latest = {}
        for row in rows:
            if row['subject'] not in latest:
                latest[row['subject']] = sourced(row)
        active = {sid for sid, item in latest.items() if item['row']['state'] == 'member'}
        scopes = {roster_scope}
        observed, missing, wanted = [], [], set()
        for request in array(query['observations'], 'observations'):
            keys(request, 'scope field event_at instrument_ids', 'observation query')
            scope, field = text(request['scope'], 'SCOPE'), text(request['field'], 'FIELD')
            event = clock(request['event_at'])
            require(event <= cutoff, 'FUTURE_EXPECTED_OBSERVATION')
            scopes.add(scope)
            for subject in ids(request['instrument_ids']):
                cell = (scope, subject, field, event)
                require(cell not in wanted, 'DUPLICATE_EXPECTED_CELL')
                wanted.add(cell)
        for scope, subject, field, event in sorted(wanted):
            record = db.execute(SELECT_ROWS + """ WHERE e.scope=? AND e.kind='observation' AND e.subject=?
                AND e.field=? AND e.event=? AND e.known<=? AND c.seq<=? ORDER BY e.known DESC LIMIT 1""",
                (scope,subject,field,event,cutoff,limit)).fetchone()
            if record:
                observed.append({'scope':scope, **sourced(record)})
            else:
                missing.append(dict(scope=scope,instrument_id=subject,field=field,event_at=event))
        attempts = []
        for scope in sorted(scopes):
            attempt = db.execute("""SELECT c.*, i.sha FROM captures c JOIN imports i ON i.seq=c.seq
                WHERE c.scope=? AND c.clock<=? AND c.seq<=? ORDER BY c.clock DESC LIMIT 1""",
                (scope,cutoff,limit)).fetchone()
            attempts.append({'scope':scope,'outcome':'NO_CAPTURE_AT_CUTOFF'} if attempt is None else
                {'scope':scope,'outcome':attempt['state'],'retrieved_at':attempt['clock'],'capture_id':attempt['id'],
                 'source':json.loads(attempt['source']),'evidence':attempt['evidence'],'input_sha256':attempt['sha'],
                 'pointer':f"/captures/{attempt['idx']}"})
    complete = bool(latest) and expected == active and not missing and all(a['outcome']=='complete' for a in attempts)
    result = {'method':'research_history_v1','as_of':cutoff,'on':on,'query_sha256':hashlib.sha256(raw).hexdigest(),
              'store_prefix':{'through':limit,'sha256':prefix},'membership_scope':roster_scope,'universe_id':universe,
              'active_members':sorted(active),'membership_events':list(latest.values()),
              'membership_evidence':'ELIGIBLE_EVENTS' if latest else 'NO_ELIGIBLE_EVENTS',
              'missing_expected_members':sorted(expected-active),'unexpected_active_members':sorted(active-expected),
              'expected_observation_count':len(wanted),'observations':observed,'missing_observations':missing,
              'source_attempts':attempts,'coverage':'MATCHED_DECLARED_SCOPE' if complete else 'INCOMPLETE',
              'rights_verified':False,'source_authenticity_verified':False,'execution_authorized':False}
    return {**result,'result_sha256':digest(result)}



def verify(store, query_file, receipt):
    _, recorded = read(receipt)
    pin = recorded['store_prefix']
    replay = snapshot(store, query_file, pin['through'], pin['sha256'])
    require(wire(replay) == wire(recorded), 'REPLAY_MISMATCH')
    with TemporaryDirectory(prefix='research-history-replay-') as tmp, closing(connection(store, False)) as source:
        replay_store = Path(tmp).resolve() / 'replay.sqlite'
        with closing(connection(replay_store, True)) as db, db:
            pass
        retained = source.execute('SELECT raw,sha FROM imports WHERE seq<=? ORDER BY seq', (pin['through'],))
        for item in retained:
            require(hashlib.sha256(item['raw']).hexdigest() == item['sha'], 'RETAINED_INPUT_HASH_MISMATCH')
            ingest_bytes(replay_store, item['raw'])
        rebuilt = snapshot(replay_store, query_file, pin['through'], pin['sha256'])
        require(wire(rebuilt) == wire(recorded), 'SOURCE_REBUILD_MISMATCH')
    return {'status':'REPLAY_MATCH','result_sha256':replay['result_sha256'],'store_prefix':pin,
            'retained_imports_rebuilt':pin['through']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for verb, name in [('ingest','captures'),('as-of','query'),('verify','query')]:
        p = commands.add_parser(verb); p.add_argument('store',type=Path); p.add_argument(name,type=Path)
        if verb == 'as-of':
            p.add_argument('--through',type=int)
            p.add_argument('--expected-prefix-sha256')
        if verb == 'verify':
            p.add_argument('receipt',type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'ingest':
            result = ingest_bytes(args.store, args.captures.read_bytes())
        elif args.command == 'as-of':
            result = snapshot(args.store, args.query, args.through, args.expected_prefix_sha256)
        else:
            result = verify(args.store, args.query, args.receipt)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, OverflowError) as error:
        print(json.dumps({'status':'REJECTED','reason':str(error)}))
        return 2
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
