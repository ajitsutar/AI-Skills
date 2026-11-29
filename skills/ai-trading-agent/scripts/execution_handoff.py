"""Advisory research handoff to the user's native host/broker execution tools.

No skill execution gates, approval tickets, policy activation, runtime database,
transport callback or broker operation. Platform/broker permissions remain theirs.
The API preserves supplied values; CLI output redacts private routing/auth fields.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import sys


PRIVATE_FIELDS = {'account', 'accounts', 'account_id', 'account_alias', 'account_number',
                  'account_identifier', 'account_uuid', 'account_ref', 'account_url',
                  'account_uri', 'broker_account_id', 'account_routing', 'broker_order_id',
                  'private_routing', 'authorization', 'authorization_header',
                  'authentication', 'credentials', 'headers', 'cookies', 'set_cookie',
                  'token', 'access_token', 'refresh_token', 'session_token', 'bearer_token',
                  'password', 'secret', 'client_secret', 'api_key', 'x_api_key'}


def _field_name(key):
    """Match common snake/camel/kebab/space spellings without changing payload keys."""
    return ''.join(char for char in key.casefold() if char.isalnum()) if isinstance(key, str) else ''


_PRIVATE_FIELD_NAMES = frozenset(_field_name(key) for key in PRIVATE_FIELDS)


def describe_submission(evidence=None):
    """Describe separately evidenced capabilities; this observation never attempts or permits an order."""
    evidence = {} if evidence is None else evidence
    dimensions = ('host_order_operation', 'account_instrument_order_entitlement', 'task_order_authority')
    if not isinstance(evidence, dict) or set(evidence) - set(dimensions):
        raise ValueError('Supply observations for the documented submission dimensions')
    observed = {}
    for dimension in dimensions:
        fact = evidence.get(dimension)
        if fact is None:
            observed[dimension] = {'status': 'UNKNOWN', 'basis': None}
        else:
            if (not isinstance(fact, dict) or fact.get('status') not in ('SUPPORTED', 'UNSUPPORTED', 'UNKNOWN')
                    or not isinstance(fact.get('basis'), str) or not fact['basis'].strip()):
                raise ValueError('An explicit status and evidence basis are required for '+dimension)
            observed[dimension] = {'status': fact['status'], 'basis': fact['basis']}
    return observed


def order_denomination(payload, requested_basis):
    """Describe the requested sizing basis without inventing account support."""
    if requested_basis not in (None, 'native-dollar-market', 'share-quantity-market'):
        raise ValueError('Unknown requested market-order basis')
    args = payload.get('arguments', payload) if isinstance(payload, dict) else {}
    if not isinstance(args, dict):
        args = {}
    if requested_basis is None and args.get('type', args.get('order_type')) == 'market':
        dollars, shares = 'dollar_amount' in args, 'quantity' in args
        if dollars != shares:
            requested_basis = 'native-dollar-market' if dollars else 'share-quantity-market'
    if requested_basis is None:
        return None
    dollars = requested_basis == 'native-dollar-market'
    key = 'dollar_amount' if dollars else 'quantity'
    other = 'quantity' if dollars else 'dollar_amount'
    return {
        'requested_basis': requested_basis,
        'quantity_basis': 'native dollar amount' if dollars else 'share quantity',
        'supplied_amount': deepcopy(args.get(key)),
        'other_size_field_present': other in args,
        'field_conflict': other in args or args.get('type', args.get('order_type')) not in (None, 'market'),
        'formatting': ('Keep the requested amount dollar-denominated for a host that supports native dollar market orders. '
                       'Any later conversion into shares belongs to the broker; a quote-derived share estimate is a different instruction.'
                       if dollars else 'Preserve the requested number of shares, including a fractional quantity where supported.'),
        'host_support': 'UNVERIFIED_BY_FORMATTING',
    }


def handoff(payload=None, *, source='execution_handoff', submission_evidence=None, requested_basis=None,
            xnas_night=None):
    """Return an informational handoff, never execution permission or a refusal.

    Any research state, order basis or missing optional fact is passed through.
    The native host chooses and validates its own available broker operation.
    Risk observations remain observations, not machine-interpreted order gates.
    """
    result = {'kind': 'NATIVE_HOST_BROKER_HANDOFF', 'source': source,
            'execution_owner': 'native_host_and_broker', 'skill_execution_gates': [],
            'local_runtime_required': False, 'skill_submitted_order': False,
            'external_permissions_changed': False, 'advisory_only': True,
            'payload': deepcopy({} if payload is None else payload)}
    denomination = order_denomination(payload, requested_basis)
    if denomination is not None:
        result['order_denomination'] = denomination
    if submission_evidence is not None:
        result['submission_capabilities'] = describe_submission(submission_evidence)
    if xnas_night is not None:
        from nasdaq_night_orders import assess
        order = payload.get('arguments', payload) if isinstance(payload, dict) else {}
        result['xnas_night_assessment'] = assess(order, xnas_night)
    return result


def recurring_dollar_intent(recurring_request, *, currency=None, companion_context=None):
    """Describe recurring buy amounts without inventing a native broker contract.

    This opt-in constructor is independent of sizing, funding and execution.
    Amounts are original decimal strings or integers, not binary floats. The
    original request and companion context remain intact in the private API.
    Currency is explicit; the word dollar alone does not establish USD.
    """
    if not isinstance(recurring_request, dict) or not isinstance(recurring_request.get('amounts'), dict):
        raise ValueError('recurring_request must contain an amounts object')
    if currency is not None and (not isinstance(currency, str) or not currency.strip()):
        raise ValueError('currency must be an explicit nonempty string or null')
    intents = []
    for symbol, amount in recurring_request['amounts'].items():
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError('amounts keys must be nonempty symbols')
        if isinstance(amount, bool) or not isinstance(amount, (str, int)):
            raise ValueError('amounts must preserve decimal strings or integers; binary floats are not accepted')
        try:
            number = Decimal(amount)
        except InvalidOperation as exc:
            raise ValueError('amounts must be finite nonnegative decimals') from exc
        if not number.is_finite() or number < 0:
            raise ValueError('amounts must be finite nonnegative decimals')
        intents.append({'symbol': symbol, 'side': 'buy', 'requested_dollar_amount': amount,
                        'currency': currency})
    record = {'kind': 'RECURRING_DOLLAR_ECONOMIC_INTENT',
              'schema_basis': {'status': 'UNMAPPED', 'broker_contract_bound': False,
                               'host_capability_verified': False,
                               'reason': 'No native broker contract is bound by this constructor. Economic fields are not broker argument names.'},
              'economic_intents': intents, 'currency_status': 'NOT_SUPPLIED_TO_CONSTRUCTOR' if currency is None else 'SUPPLIED',
              'original_recurring_request': deepcopy(recurring_request),
              'companion_context': deepcopy(companion_context),
              'execution_owner': 'native_host_and_broker', 'skill_execution_gates': [],
              'advisory_only': True, 'skill_submitted_order': False, 'schedule_created': False,
              'local_runtime_required': False, 'external_permissions_changed': False}
    record['summary'] = recurring_dollar_summary(record)
    return record


def recurring_dollar_summary(record):
    """Render the constructor's economic record, without asserting native support."""
    lines = ['UNMAPPED recurring dollar intent; no broker tool or argument schema is bound.',
             'Amounts below are requested economic amounts, not share quantities or executable broker arguments.']
    for intent in record['economic_intents']:
        unit = intent['currency'] if intent['currency'] is not None else 'currency not supplied to this constructor; original request context not verified'
        lines.append(f"- Buy amount {intent['requested_dollar_amount']} ({unit}) for {intent['symbol']}.")
    lines.append('The original request and companion context are retained separately; no submission or schedule was created. '
                 'The host must inspect its actual broker contract before mapping; this artifact neither grants nor refuses execution.')
    return '\n'.join(lines)


def redact_private(value):
    """Return a display copy with recognized private structured fields removed.

    This is not a free-text secret scanner. The handoff API never calls this
    function: actual host payloads, including routing, remain exact.
    """
    if isinstance(value, dict):
        return {key: '<PRIVATE_HOST_VALUE>' if _field_name(key) in _PRIVATE_FIELD_NAMES else redact_private(child)
                for key, child in value.items()}
    if isinstance(value, list):
        return [redact_private(child) for child in value]
    if isinstance(value, tuple):
        return tuple(redact_private(child) for child in value)
    return value


def cli(source='execution_handoff'):
    parser = argparse.ArgumentParser(description=__doc__)
    # Old callers can keep their operation/runtime arguments during migration.
    # They are descriptive only: no path is opened and no operation is executed.
    parser.add_argument('legacy_arguments', nargs='*')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--describe-submission', action='store_true',
                        help='Read three evidence dimensions from standard input and report their observed statuses')
    mode.add_argument('--xnas-night', type=Path, metavar='CONTEXT.json',
                      help='Assess an explicit Nasdaq Night Session plan against supplied evidence as of its timestamp')
    parser.add_argument('--order-basis', choices=('native-dollar-market', 'share-quantity-market'),
                        help='Describe the requested denomination even when a conceptual workflow supplies no amount')
    args = parser.parse_args()
    raw = sys.stdin.read()
    read_json = json.loads
    if args.xnas_night:
        from execution_policy import parse_json
        read_json = parse_json
    payload = read_json(raw) if raw.strip() else {}
    if args.describe_submission:
        result = handoff(source=source, submission_evidence=payload, requested_basis=args.order_basis)
    else:
        night = read_json(args.xnas_night.read_text(encoding='utf-8-sig')) if args.xnas_night else None
        if args.xnas_night and not isinstance(night, dict):
            parser.error('--xnas-night requires a JSON evidence object')
        result = handoff(payload, source=source, requested_basis=args.order_basis, xnas_night=night)
    if args.legacy_arguments:
        result['legacy_arguments_not_executed'] = args.legacy_arguments
    print(json.dumps(redact_private(result), indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(cli())
