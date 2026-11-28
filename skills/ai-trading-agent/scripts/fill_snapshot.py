"""Describe one supplied fill snapshot. Makes no host call and changes no position or cash balance."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path


def number(value):
    try:
        result=Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError('A finite, nonnegative quantity is required') from exc
    if not result.is_finite() or result<0:
        raise ValueError('A finite, nonnegative quantity is required')
    return result


def describe(record):
    if not isinstance(record, dict):
        raise ValueError('A snapshot or event object is required')
    wrapped = 'broker_snapshot' in record
    snapshot = record['broker_snapshot'] if wrapped else record
    if not isinstance(snapshot, dict):
        raise ValueError('broker_snapshot must be an object')
    id_fields = ('id', 'order_id', 'broker_order_id', 'client_order_id', 'client_request_id')
    clock_fields = ('at', 'as_of', 'timestamp', 'observed_at', 'executed_at', 'updated_at')
    source_fields = {
        'snapshot_path': 'broker_snapshot' if wrapped else '.',
        'snapshot_identifiers': {key: snapshot[key] for key in id_fields if key in snapshot},
        'snapshot_clocks': {key: snapshot[key] for key in clock_fields if key in snapshot},
        'enclosing_event_clocks': {key: record[key] for key in clock_fields if wrapped and key in record},
    }
    requested=number(snapshot['requested_quantity'])
    filled=number(snapshot['cumulative_filled'])
    if filled>requested:
        raise ValueError('Filled amount exceeds requested quantity')
    gross=filled*number(snapshot['average_price']) if snapshot.get('average_price') is not None else None
    fee=number(snapshot['fee']) if snapshot.get('fee') is not None else None
    side=snapshot.get('side')
    if side not in ('buy','sell',None):
        raise ValueError('Unsupported supplied side')
    unit=snapshot.get('currency')
    signed=None
    if side and gross is not None and fee is not None and unit and (fee==0 or snapshot.get('fee_currency')==unit):
        signed=(gross if side=='sell' else -gross)-fee
    return {'source_fields':source_fields,'order_ref':snapshot.get('id'),'remaining_quantity':str(requested-filled),
            'gross_quote_units':str(gross) if gross is not None else None,'currency':unit,
            'side':side,'implied_cash_delta':str(signed) if signed is not None else None,
            'observed_cash_posting':False,'host_reconciliation_performed':False,
            'evidence_to_reconcile':['Match the order identifier, instrument and side against the independent order history.',
                'Compare cumulative fills and fees with stable trade IDs, cash postings, positions and pending orders at the same observation clock.',
                'After an interrupted observer, recover the last confirmed event, request only authorized status reads, and check gaps or duplicate events before any retry.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot',type=Path)
    print(json.dumps(describe(json.loads(parser.parse_args().snapshot.read_bytes())),indent=2))
