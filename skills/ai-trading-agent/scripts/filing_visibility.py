"""Reconcile an accession inventory with retained public-feed metadata and archive witnesses."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
from io import BytesIO, StringIO
import json
from pathlib import Path
import re

from evidence_storage import bounded_read, safe_path, sha
from point_in_time_data import strict_load
from quant_data_contracts import instant, require, text

MAX_FILE = 32 * 1024 * 1024
MAX_ROWS = 250_000
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
CHANNELS = ('Rss', 'Efts')
VISIBILITY = ('witnessed_by_cutoff', 'precutoff_detection_witnessed_later',
              'precutoff_detection_archive_unconfirmed', 'only_after_cutoff',
              'no_detection', 'unknown_detection_time', 'clock_conflict')


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()), 'INVALID_FIELDS: ' + names)


def pinned(root, ref, limit):
    fields(ref, 'path sha256')
    require(isinstance(ref['sha256'], str) and re.fullmatch('[a-f0-9]{64}', ref['sha256']), 'EXPECTED_SHA256')
    raw = bounded_read(safe_path(root, ref['path']), limit)
    require(sha(raw) == ref['sha256'], 'SOURCE_SHA256_MISMATCH: ' + ref['path'])
    return raw


def accession(value, vendor=False):
    if isinstance(value, str):
        if re.fullmatch('[0-9]{10}-[0-9]{2}-[0-9]{6}', value):
            return value
        if re.fullmatch('[0-9]{18}', value) or (vendor and re.fullmatch('[1-9][0-9]{8,16}', value)):
            digits = value.zfill(18)
            return f'{digits[:10]}-{digits[10:12]}-{digits[12:]}'
    raise ValueError('INVALID_SEC_ACCESSION')


def utc(value):
    return value.isoformat().replace('+00:00', 'Z') if value is not None else None


def csv_rows(raw, required):
    reader = csv.DictReader(StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    names = reader.fieldnames or []
    require(len(set(names)) == len(names) and all(names) and set(required.split()) <= set(names),
            'INVALID_CSV_COLUMNS: ' + required)
    for number, row in enumerate(reader, 1):
        require(number <= MAX_ROWS, 'CSV_ROW_LIMIT')
        require(None not in row and None not in row.values(), f'CSV_ROW_WIDTH: record {number}')
        yield row


def datamule_rows(raw):
    """Read native Datamule websocket.parquet without trusting a recoded accession table."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ValueError('DATAMULE_PARQUET_REQUIRES_PYARROW_OR_AN_ORIGINAL_CSV_SOURCE') from exc
    file = pq.ParquetFile(BytesIO(raw))
    try:
        columns = ['accession', 'source', 'detected_time']
        schema = file.schema_arrow
        require(schema.names == columns and schema.types == [pa.string(), pa.string(), pa.int64()],
                'UNEXPECTED_DATAMULE_PARQUET_SCHEMA')
        meta = file.metadata
        require(meta.num_rows <= MAX_ROWS and sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
                <= 128 * 1024 * 1024, 'PARQUET_SIZE_LIMIT')
        for batch in file.iter_batches(batch_size=2048):
            for row in batch.to_pylist():
                epoch = row['detected_time']
                detected = None if epoch is None else EPOCH + timedelta(seconds=epoch)
                yield accession(row['accession'], vendor=True), row['source'], detected
    finally:
        file.close()


def observations(raw, file_format):
    if file_format == 'datamule_parquet':
        yield from datamule_rows(raw)
        return
    require(file_format == 'csv', 'UNSUPPORTED_SNAPSHOT_FORMAT')
    for row in csv_rows(raw, 'accession source detected_utc'):
        detected = instant(row['detected_utc']) if row['detected_utc'] else None
        yield accession(row['accession']), row['source'], detected


def public_witness(root, ref, snapshot_digest):
    if ref is None:
        return None, None
    doc = strict_load(pinned(root, ref, 64 * 1024).decode('utf-8-sig'))
    fields(doc, 'snapshot_sha256 observed_at source_ref basis')
    require(doc['snapshot_sha256'] == snapshot_digest, 'WITNESS_SNAPSHOT_MISMATCH')
    require(doc['basis'] in ('public_observation', 'publisher_timestamp'), 'UNSUPPORTED_WITNESS_BASIS')
    text(doc['source_ref'], 'ARCHIVE_SOURCE_REF')
    when = instant(doc['observed_at'])
    return {**doc, 'observed_at': utc(when)}, when if doc['basis'] == 'public_observation' else None


def classify(key, acceptance, records, witnesses, cutoff):
    clocks = []
    pre, public_pre = [], []
    issues = set()
    missing_clock = False
    details = []
    for snapshot_id, channel, detected in records:
        observed = witnesses[snapshot_id]
        details.append({'snapshot': snapshot_id, 'source': channel, 'detected_utc': utc(detected)})
        if detected is None:
            missing_clock = True
            continue
        clocks.append(detected)
        if acceptance is not None and detected < acceptance:
            issues.add('DETECTION_PRECEDES_ACCEPTANCE')
        if observed is not None and detected > observed:
            issues.add('DETECTION_POSTDATES_ARCHIVE_OBSERVATION')
        if detected <= cutoff:
            pre.append(observed)
            if observed is not None and detected <= observed <= cutoff:
                public_pre.append(detected)
    if issues:
        visibility = 'clock_conflict'
    elif public_pre:
        visibility = 'witnessed_by_cutoff'
    elif any(when is not None for when in pre):
        visibility = 'precutoff_detection_witnessed_later'
    elif pre:
        visibility = 'precutoff_detection_archive_unconfirmed'
    elif missing_clock:
        visibility = 'unknown_detection_time'
    elif clocks:
        visibility = 'only_after_cutoff'
    else:
        visibility = 'no_detection'
    accepted = 'unknown' if acceptance is None else 'by_cutoff' if acceptance <= cutoff else 'after_cutoff'
    return {'accession': key, 'accepted_utc': utc(acceptance), 'acceptance': accepted,
            'visibility': visibility, 'clock_issues': sorted(issues), 'detections': details,
            'first_detection_utc': utc(min(clocks, default=None)),
            'first_detection_in_precutoff_witnessed_archive_utc': utc(min(public_pre, default=None))}


def audit(raw_manifest, root):
    doc = strict_load(raw_manifest.decode('utf-8-sig'))
    fields(doc, 'schema_version cutoff scope inventory snapshots')
    require(type(doc['schema_version']) is int and doc['schema_version'] == 1, 'SCHEMA_VERSION')
    cutoff = instant(doc['cutoff'])
    text(doc['scope'], 'EXPECTED_SCOPE_DESCRIPTION')
    require(isinstance(doc['snapshots'], list) and len(doc['snapshots']) <= 16, 'EXPECTED_UP_TO_16_SNAPSHOTS')
    inventory = {}
    raw = pinned(root, doc['inventory'], MAX_FILE)
    for row in csv_rows(raw, 'accession accepted_utc'):
        key = accession(row['accession'])
        require(key not in inventory, 'DUPLICATE_INVENTORY_ACCESSION: ' + key)
        inventory[key] = instant(row['accepted_utc']) if row['accepted_utc'] else None

    snapshots, witnesses = [], {}
    matches = defaultdict(list)
    total_rows = 0
    for snapshot in doc['snapshots']:
        fields(snapshot, 'id format observations witness')
        sid = text(snapshot['id'], 'SNAPSHOT_ID_REQUIRED')
        require(sid not in witnesses, 'DUPLICATE_SNAPSHOT_ID')
        ref = snapshot['observations']
        data = pinned(root, ref, MAX_FILE)
        witness, witnesses[sid] = public_witness(root, snapshot['witness'], ref['sha256'])
        counts = Counter(dict.fromkeys(('input_rows', 'other_channel', 'outside_inventory',
                                        'scoped_distinct', 'scoped_duplicates'), 0))
        seen = set()
        for key, channel, detected in observations(data, snapshot['format']):
            total_rows += 1
            require(total_rows <= MAX_ROWS, 'TOTAL_OBSERVATION_ROW_LIMIT')
            counts['input_rows'] += 1
            text(channel, 'OBSERVATION_SOURCE_REQUIRED')
            if channel not in CHANNELS:
                counts['other_channel'] += 1
            elif key not in inventory:
                counts['outside_inventory'] += 1
            elif (key, channel, detected) in seen:
                counts['scoped_duplicates'] += 1
            else:
                seen.add((key, channel, detected))
                counts['scoped_distinct'] += 1
                matches[key].append((sid, channel, detected))
        snapshots.append({**snapshot, 'archive_observation': witness, 'row_counts': dict(counts)})

    rows = [classify(key, inventory[key], matches[key], witnesses, cutoff) for key in sorted(inventory)]
    visibility = Counter(dict.fromkeys(VISIBILITY, 0))
    acceptance = Counter(dict.fromkeys(('by_cutoff', 'after_cutoff', 'unknown'), 0))
    for row in rows:
        visibility[row['visibility']] += 1
        acceptance[row['acceptance']] += 1
    return {'status': 'REPLAYED', 'manifest_sha256': sha(raw_manifest), 'scope': doc['scope'],
            'inventory': doc['inventory'], 'cutoff': utc(cutoff), 'scoped_accessions': len(rows),
            'snapshots': snapshots, 'visibility_counts': dict(visibility), 'acceptance_counts': dict(acceptance),
            'scope_limit': 'Supplied accession inventory and scoped feed metadata. Source authenticity, earliest global publication, disclosure contents and financial values are unestablished.',
            'rows': rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--source-root', type=Path, help='Directory of the pinned inputs (default: manifest directory)')
    args = parser.parse_args(argv)
    try:
        result = audit(bounded_read(args.manifest, 1024 * 1024), args.source_root or args.manifest.parent)
    except (ValueError, csv.Error, OSError, OverflowError) as error:
        print(json.dumps({'status': 'REJECTED', 'reason': str(error)}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
