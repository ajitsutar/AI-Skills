"""Describe an explicit XNAS Night Session plan using supplied, time-bound evidence."""
from datetime import datetime
from decimal import Decimal, InvalidOperation


CHECKS = ('venue_session_open', 'broker_route', 'account_access', 'instrument_eligible',
          'trading_active', 'order_terms')
MAX_ORDER_PRICE = Decimal('199999.99')  # Nasdaq Equity 4, Rule 4703(c).


def _positive(value):
    if type(value) not in (int, float, str, Decimal):
        return None
    try:
        price = Decimal(str(value))
    except InvalidOperation:
        return None
    return price if price.is_finite() and price > 0 else None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _instant(value):
    value = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('XNAS_NIGHT_OFFSET_TIMESTAMP_REQUIRED')
    return value


def assess(order, context, *, at=None, asset_class=None):
    """Report evidence for the stated instant. Never submit, modify or re-enter an order."""
    from nasdaq_sessions import classify

    if not isinstance(context, dict) or not isinstance(order, dict):
        raise ValueError('XNAS_NIGHT_OBJECT_REQUIRED')
    checks = context.get('checks', {})
    if not isinstance(checks, dict) or set(checks) - set(CHECKS):
        raise ValueError('XNAS_NIGHT_INVALID_CHECKS')
    unsupported, unknown = [], []
    basis = {}
    for name in CHECKS:
        fact = checks.get(name, {})
        if not isinstance(fact, dict) or fact.get('status', 'UNKNOWN') not in ('SUPPORTED', 'UNSUPPORTED', 'UNKNOWN'):
            raise ValueError('XNAS_NIGHT_INVALID_STATUS:' + name)
        status = fact.get('status', 'UNKNOWN')
        if status == 'UNKNOWN' or not _text(fact.get('basis')):
            unknown.append(name)
        elif status == 'UNSUPPORTED':
            unsupported.append(name)
        basis[name] = fact.get('basis')

    def match(name, supplied, expected):
        if not _text(supplied) or not _text(expected):
            unknown.append(name)
        elif supplied != expected:
            unsupported.append(name)

    observed_at = context.get('at')
    when = at if at is not None else observed_at
    schedule = classify(when) if when is not None else None
    if schedule is None or schedule['session'] == 'unverified':
        unknown.append('scheduled_session')
    elif schedule['session'] != 'night':
        unsupported.append('outside_scheduled_night')
    if observed_at is None or at is not None and _instant(observed_at) != _instant(at):
        unknown.append('evidence_as_of')
    mode = context.get('evidence_mode')
    if mode not in ('hypothetical', 'observed'):
        unknown.append('evidence_mode')
    match('venue', context.get('venue'), 'XNAS')
    symbol = order.get('symbol', order.get('instrument'))
    match('instrument', context.get('instrument'), symbol)
    kind = context.get('asset_class')
    if asset_class is not None:
        match('asset_class_binding', kind, asset_class)
    if not _text(kind):
        unknown.append('asset_class')
    elif kind not in ('equity', 'etf'):
        unsupported.append('asset_class')
    order_type = order.get('order_type', order.get('type'))
    if order_type is None:
        unknown.append('order_type')
    elif order_type != 'limit':
        unsupported.append('plain_priced_limit_required')
    limit_price = _positive(order.get('limit_price'))
    if order.get('limit_price') is None:
        unknown.append('positive_limit_price')
    elif limit_price is None or limit_price > MAX_ORDER_PRICE:
        unsupported.append('invalid_limit_price')
    if order.get('side') not in ('buy', 'sell'):
        unknown.append('side')
    qty = _positive(order.get('quantity'))
    if qty is None or 'dollar_amount' in order:
        unknown.append('share_quantity')
    elif qty != qty.to_integral_value() or qty > 999999:
        unsupported.append('direct_xnas_share_quantity')
    tif = order.get('time_in_force')
    match('time_in_force_binding', context.get('time_in_force'), tif)
    if tif in ('AFTER_HOURS', 'ON_OPEN', 'ON_CLOSE', 'MIOC', 'MDAY', 'ETC'):
        unsupported.append('night_time_in_force')
    elif tif not in ('SDAY', 'IOC'):
        unknown.append('unmapped_time_in_force')
    # Host-specific attributes can change execution economics, including pegging
    # or auction participation. Only qualify a plain, unambiguous limit order.
    known = {'symbol', 'instrument', 'side', 'quantity', 'order_type', 'type', 'limit_price',
             'time_in_force', 'venue', 'asset_class'}
    if set(order) - known:
        unknown.append('unmapped_order_fields')
    if any(order.get(key) not in (None, '', False, 'none') for key in ('peg', 'pegged', 'auction', 'cross')):
        unsupported.append('pegged_or_auction_order')
    for name in ('venue', 'asset_class'):
        if name in order:
            match(name + '_binding', order[name], context.get(name))
    for alias, canonical in (('symbol', 'instrument'), ('type', 'order_type')):
        if alias in order and canonical in order:
            match(canonical + '_aliases', order[alias], order[canonical])

    expected_terms = {'venue': context.get('venue'), 'asset_class': kind, 'symbol': symbol,
                      'side': order.get('side'), 'quantity': order.get('quantity'),
                      'order_type': order_type, 'limit_price': order.get('limit_price'),
                      'time_in_force': tif}
    bound_terms = checks.get('order_terms', {}).get('terms')
    if not isinstance(bound_terms, dict):
        unknown.append('order_terms_binding')
    else:
        if set(bound_terms) - set(expected_terms):
            unknown.append('unmapped_evidence_terms')
        for field, requested in expected_terms.items():
            observed = bound_terms.get(field)
            reason = 'order_terms_' + field
            if field in ('quantity', 'limit_price'):
                # A binary float may already have rounded a different decimal input.
                if type(requested) is float or type(observed) is float:
                    unknown.append(reason)
                    continue
                requested, observed = _positive(requested), _positive(observed)
                if requested is None or observed is None:
                    unknown.append(reason)
                elif requested != observed:
                    unsupported.append(reason)
            else:
                match(reason, observed, requested)
    status = ('UNSUPPORTED' if unsupported else 'UNKNOWN' if unknown else
              'HYPOTHETICAL_ONLY' if mode == 'hypothetical' else 'SUPPORTED_BY_SUPPLIED_EVIDENCE')
    return {'status': status, 'as_of': observed_at, 'evidence_mode': mode, 'schedule': schedule,
            'unsupported': unsupported, 'unknown': unknown, 'evidence_basis': basis,
            'time_in_force': tif, 'reentry_planned': False}
