"""Check retained SEC Dolt mirror counts and keyset pages at one immutable revision."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from evidence_storage import bounded_read, safe_path
from point_in_time_data import strict_load
from quant_data_contracts import require

TABLES = {
    'sub': ('adsh', 'adsh', {'adsh','cik','form','filed','period','accepted','name','sic','fy','fp'}),
    'num': ('mirror_rowid', 'rowid', {'mirror_rowid','adsh','tag','version','ddate','qtrs','uom','segments','coreg','value','footnote'}),
}
MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
MAX_PAGES = 4096


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), 'INVALID_MANIFEST_FIELDS')


def integer(raw):
    require(type(raw) in (str, int) and re.fullmatch(r'0|[1-9][0-9]{0,18}', str(raw)), 'EXPECTED_NONNEGATIVE_INTEGER')
    return int(raw)


def row_key(raw, table):
    if table == 'num':
        value = integer(raw)
        require(0 < value <= 2**63 - 1, 'POSITIVE_MIRROR_ROWID_REQUIRED')
        return value
    require(type(raw) is str and re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}', raw), 'SEC_ACCESSION_REQUIRED')
    return raw


def contract(scope):
    fields(scope, 'id table columns equals')
    require(type(scope['id']) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', scope['id']), 'SCOPE_ID')
    table = scope['table']
    require(table in TABLES, 'UNSUPPORTED_SEC_TABLE')
    alias, _, allowed = TABLES[table]
    columns, filters = scope['columns'], scope['equals']
    require(type(columns) is list and len(columns) > 0 and columns[0] == alias
            and all(type(c) is str and c in allowed for c in columns) and len(set(columns)) == len(columns),
            'FIRST_COLUMN_MUST_BE_UNIQUE_KEY_AND_COLUMNS_DISTINCT')
    require(type(filters) is dict and set(filters) <= set(columns)-{'mirror_rowid'}
            and all(type(v) is str and re.fullmatch(r'[A-Za-z0-9 _./:-]{1,120}', v) for v in filters.values()),
            'UNSUPPORTED_SCOPE_FILTER')


def sql(scope, size, count=False, after=None):
    table, columns = scope['table'], scope['columns']
    alias, key, _ = TABLES[table]
    predicates = [f"{c} = '{v}'" for c, v in sorted(scope['equals'].items())]
    if after is not None:
        cursor = str(after) if table == 'num' else f"'{after}'"
        predicates.append(f'{key} > {cursor}')
    where = ' WHERE ' + ' AND '.join(predicates) if predicates else ''
    if count:
        return (f'SELECT COUNT(*) AS row_count, COUNT(DISTINCT {key}) AS unique_keys, '
                f'MIN({key}) AS first_key, MAX({key}) AS last_key FROM {table}{where}')
    selected = [f'{key} AS {alias}' if c == alias and key != alias else c for c in columns]
    return f"SELECT {', '.join(selected)} FROM {table}{where} ORDER BY {key} ASC LIMIT {size}"


def audit(raw_manifest, source_root):
    doc = strict_load(raw_manifest.decode('utf-8-sig'))
    fields(doc, 'schema_version owner repository revision page_size expected_scopes captures')
    require(type(doc['schema_version']) is int and doc['schema_version'] == 1, 'SCHEMA_VERSION')
    for label in ('owner','repository'):
        require(type(doc[label]) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', doc[label]), 'REPOSITORY_IDENTIFIER')
    rev = doc['revision']
    require(type(rev) is str and re.fullmatch(r'(?:[a-v0-9]{32}|[a-f0-9]{40})', rev), 'IMMUTABLE_DOLT_REVISION_REQUIRED')
    size = doc['page_size']
    require(type(size) is int and 1 <= size <= 1000, 'PAGE_SIZE_1_TO_1000')
    scopes, captures = doc['expected_scopes'], doc['captures']
    require(type(scopes) is list and 0 < len(scopes) <= 128 and type(captures) is dict, 'BOUNDED_EXPECTED_SCOPES')
    for scope in scopes:
        contract(scope)
    scope_ids = {s['id'] for s in scopes}
    require(len(scope_ids) == len(scopes) and set(captures) <= scope_ids, 'DUPLICATE_OR_UNREQUESTED_SCOPE')
    total = 0
    page_refs = 0
    for capture in captures.values():
        fields(capture, 'count pages')
        require(type(capture['pages']) is list, 'PAGES_ARRAY')
        page_refs += len(capture['pages'])
    require(page_refs <= MAX_PAGES, 'PAGE_BUDGET_EXCEEDED')

    def response(ref, statement, expected_columns):
        nonlocal total
        fields(ref, 'path sha256')
        require(type(ref['sha256']) is str and re.fullmatch(r'[a-f0-9]{64}', ref['sha256']), 'RESPONSE_SHA256')
        payload = bounded_read(safe_path(source_root, ref['path']), min(MAX_TOTAL-total, MAX_FILE))
        total += len(payload)
        require(hashlib.sha256(payload).hexdigest() == ref['sha256'], 'RESPONSE_HASH_MISMATCH')
        data = strict_load(payload.decode('utf-8-sig'))
        require(type(data) is dict and (data.get('repository_owner'), data.get('repository_name'), data.get('commit_ref'))
                == (doc['owner'], doc['repository'], rev), 'RESPONSE_REPOSITORY_OR_REVISION_MISMATCH')
        require(data.get('sql_query') == statement, 'RETAINED_QUERY_MISMATCH')
        status, message = data.get('query_execution_status'), data.get('query_execution_message')
        require(type(status) is str and type(message) is str, 'NATIVE_QUERY_STATUS_REQUIRED')
        if status != 'Success' or message.strip():
            return None, {'status':status, 'message':message}
        schema, rows = data.get('schema'), data.get('rows')
        require(type(schema) is list and [s.get('columnName') for s in schema] == expected_columns
                and type(rows) is list and all(type(row) is dict and set(row) == set(expected_columns) for row in rows),
                'RESPONSE_SCHEMA_OR_ROWS_MISMATCH')
        return rows, None

    results = []
    for scope in scopes:
        sid, table = scope['id'], scope['table']
        cap = captures.get(sid, {'count':None, 'pages':[]})
        count_sql = sql(scope, size, count=True)
        issues, failures = [], []
        count = first = last = None
        if cap['count'] is None:
            issues.append('NO_INDEPENDENT_COUNT')
        else:
            count_rows, error = response(cap['count'], count_sql, ['row_count','unique_keys','first_key','last_key'])
            if error:
                issues.append('COUNT_SOURCE_LIMIT_OR_ERROR')
                failures.append(error)
            else:
                require(len(count_rows) == 1, 'COUNT_REQUIRES_ONE_AGGREGATE_ROW')
                row = count_rows[0]
                count = integer(row['row_count'])
                require(integer(row['unique_keys']) == count, 'COUNT_DOES_NOT_ESTABLISH_UNIQUE_NONNULL_KEY')
                if count:
                    first, last = (row_key(row[c], table) for c in ('first_key','last_key'))
                    require(first <= last and (first == last) == (count == 1), 'COUNT_BOUNDARY_CONFLICT')
                else:
                    require(row['first_key'] is None and row['last_key'] is None, 'EMPTY_COUNT_BOUNDARY_CONFLICT')
        seen = 0
        observed_first = cursor = None
        pages = []
        ended = False
        retry_after = None
        for ref in cap['pages']:
            require(not ended, 'PAGE_AFTER_TERMINAL_OR_FAILED_PAGE')
            retry_after = cursor
            page_sql = sql(scope, size, after=cursor)
            rows, error = response(ref, page_sql, scope['columns'])
            if error:
                issues.append('PAGE_SOURCE_LIMIT_OR_ERROR')
                failures.append(error)
                pages.append({'sha256':ref['sha256'], 'after':cursor, 'status':error['status']})
                ended = True
                continue
            require(len(rows) <= size, 'PAGE_EXCEEDS_QUERY_LIMIT')
            after = cursor
            for row in rows:
                require(all(row[c] == value for c, value in scope['equals'].items()), 'ROW_OUTSIDE_FILTER_SCOPE')
                key = row_key(row[scope['columns'][0]], table)
                require(cursor is None or key > cursor, 'PAGE_KEYS_NOT_STRICTLY_INCREASING')
                if observed_first is None:
                    observed_first = key
                cursor = key
            seen += len(rows)
            pages.append({'sha256':ref['sha256'], 'after':after, 'rows':len(rows),'last':cursor})
            ended = len(rows) < size
        if not cap['pages']:
            issues.append('NO_PAGE_CAPTURE')
        if count is not None:
            if seen != count:
                issues.append('COUNT_MISMATCH')
            if (observed_first, cursor) != (first, last):
                issues.append('KEY_BOUNDARY_MISMATCH')
        results.append({'scope':sid, 'table':table, 'status':'INCOMPLETE' if issues else 'MATCHED_MIRROR_SCOPE',
            'query_scope':scope, 'count_query':count_sql, 'count_sha256':cap['count']['sha256'] if cap['count'] else None,
            'count':count, 'count_first_key':first, 'count_last_key':last,'accepted_rows':seen,
            'observed_first_key':observed_first, 'observed_last_key':cursor, 'pages':pages, 'issues':issues,
            'native_errors':failures,
            'next_page_query':sql(scope, size, after=retry_after if ended else cursor) if issues else None})
    complete = all(r['status'] == 'MATCHED_MIRROR_SCOPE' for r in results)
    return {'status':'MATCHED_REQUESTED_MIRROR_SCOPES' if complete else 'INCOMPLETE_MIRROR_COVERAGE',
            'repository':doc['owner']+'/'+doc['repository'],'revision':rev,'scopes':results,
            'manifest_sha256':hashlib.sha256(raw_manifest).hexdigest(),'retained_response_bytes':total,
            'primary_edgar_population_verified':False,'historical_availability_verified':False,
            'source_authenticity_verified':False,'execution_authorized':False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    parser.add_argument('--source-root', type=Path, required=True)
    args = parser.parse_args()
    try:
        require(args.source_root.is_dir(), 'RETAINED_SOURCE_DIRECTORY_REQUIRED')
        report = audit(bounded_read(args.request, MAX_FILE), args.source_root)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, RecursionError) as exc:
        report = {'status':'REJECTED_EVIDENCE','reason':str(exc)}
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['status'] == 'MATCHED_REQUESTED_MIRROR_SCOPES' else 2


if __name__ == '__main__':
    raise SystemExit(main())
