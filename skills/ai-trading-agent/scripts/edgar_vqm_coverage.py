"""Match a retained SEC exchange table and inspect financial gaps without scoring."""
import ast
from collections import Counter, defaultdict
from datetime import date, datetime, time
import re
from research_calendar import research_zone

from price_audit import timestamp
from public_research import digest, profile, require
from sec_identity import parse


# Nasdaq Trader primary listing exchange codes for exchanges with an SEC table label.
EXCHANGES = {'Q': 'NASDAQ', 'N': 'NYSE', 'A': 'NYSE AMERICAN', 'P': 'NYSE ARCA',
             'Z': 'CBOE BZX', 'V': 'IEX'}
FINANCIALS = ('income', 'balance', 'cashflow')


def completed_anchor(document, cutoff):
    day = date.fromisoformat(document['price_date'])
    decision = timestamp(cutoff)
    zone = research_zone('America/New_York')
    require(day <= decision.astimezone(zone).date(), 'ANCHOR_AFTER_INFORMATION_CUTOFF')
    if document.get('fictional') is True:
        # Synthetic grids may include weekends and have a fixed 16:00 Eastern close.
        close = datetime.combine(day, time(16), zone)
    else:
        from trading_calendar import sessions
        records = sessions(str(day), str(day))
        require(len(records) == 1, 'ANCHOR_IS_NOT_AN_XNYS_SESSION')
        close = timestamp(records[0]['close'])
    require(close <= decision, 'ANCHOR_CLOSE_AFTER_INFORMATION_CUTOFF')
    return day


class TickerIdentities:
    def __init__(self, raw, available_at, cutoff):
        require(timestamp(available_at) <= timestamp(cutoff), 'SEC_IDENTITY_AFTER_CUTOFF')
        rows, metadata, issues = parse({'data': raw, 'raw_complete': True}, '')
        require(metadata['table_format'] == 'exchange_table' and not issues,
                'VALID_SEC_EXCHANGE_TABLE_REQUIRED')
        self.symbols = defaultdict(list)
        for row in rows:
            symbol = row['ticker'].upper().replace('.', '-')
            payload = row['payload']
            self.symbols[symbol].append((payload['cik'].zfill(10), payload['exchange'].upper()
                                         if payload['exchange'] else None))
        self.available_at = available_at

    def resolve(self, row):
        symbol = row['symbol'].upper().replace('.', '-')
        matches = self.symbols.get(symbol, [])
        if not matches:
            return None, 'NO_SEC_TICKER_MATCH'
        if len(matches) != 1:
            return None, 'AMBIGUOUS_SEC_TICKER_MATCH'
        cik, exchange = matches[0]
        code = row.get('listing_exchange_code')
        if code is not None and (code not in EXCHANGES or EXCHANGES[code] != exchange):
            return None, 'SEC_EXCHANGE_NOT_CONFIRMED'
        return cik, None

    def for_roster(self, rows):
        matches = {row['symbol']: self.resolve(row) for row in rows}
        issuers = defaultdict(set)
        ciks = defaultdict(set)
        for row in rows:
            cik, _ = matches[row['symbol']]
            if cik:
                issuers[cik].add(row['issuer_id'])
                ciks[row['issuer_id']].add(cik)
        for row in rows:
            cik, _ = matches[row['symbol']]
            if cik and (len(issuers[cik]) != 1 or len(ciks[row['issuer_id']]) != 1):
                matches[row['symbol']] = (None, 'CONFLICTING_SEC_AND_FROZEN_ISSUER_GROUPS')
        return matches


def provider_gaps(summary):
    rows = summary.get('error_rows')
    require(isinstance(rows, list), 'NATIVE_PROVIDER_ERROR_ROWS_REQUIRED')
    if 'rows_with_errors' in summary:
        require(len(rows) == summary['rows_with_errors'], 'INCOMPLETE_ERROR_ROW_EXPORT')
    gaps = {}
    for row in rows:
        symbol = row['symbol']
        require(isinstance(symbol, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,31}', symbol)
                and symbol not in gaps, 'INVALID_OR_DUPLICATE_ERROR_SYMBOL')
        components = set()
        require(isinstance(row['errors'], list), 'ERROR_LIST_REQUIRED')
        for item in row['errors']:
            if isinstance(item, str):
                # Retained summaries can serialize individual small provider records as Python dict text.
                require(len(item) < 4096, 'ERROR_RECORD_TOO_LARGE')
                try:
                    item = ast.literal_eval(item)
                except (ValueError, SyntaxError):
                    raise ValueError('UNRECOGNIZED_PROVIDER_ERROR_RECORD') from None
            require(isinstance(item, dict), 'UNRECOGNIZED_PROVIDER_ERROR_RECORD')
            component = item.get('component')
            message = item.get('error')
            if component in FINANCIALS and message in ('ValueError:EMPTY_PROVIDER_RESPONSE',
                                                        'ValueError:EMPTY_PROVIDER_RESPONSE:' + component):
                components.add(component)
        gaps[symbol] = sorted(components)
    return {s: k for s, k in gaps.items() if k}


def disclosed_ends(source, anchor):
    """Fiscal endpoints available by the cutoff include periods without a usable quarter value."""
    ends = {end for section in ('income', 'cashflow') for series in source['fields'].get(section, {}).values()
            for end in series}
    ends.update(source.get('statement_period_ends', ()))
    return {s for s in ends if s <= anchor}


def aligned_quarter(cells, day, boundaries=()):
    """All supplied duration legs must cover one identical fiscal quarter."""
    if not cells or any(v.get('period_end') != day or not v.get('period_start') for v in cells):
        return False
    starts = {date.fromisoformat(v['period_start']) for v in cells}
    if len(starts) != 1:
        return False
    start = starts.pop()
    return (70 <= (date.fromisoformat(day) - start).days + 1 <= 105
            and all((start - date.fromisoformat(prior)).days == 1 for prior in boundaries))


def prior_quarter_ends(ends, i):
    previous = ends[i + 1:i + 2]
    if i == 3:
        # Sparse histories may have a fifth disclosure years before the four under study.
        previous = [p for p in previous if 60 <= (date.fromisoformat(ends[i]) - date.fromisoformat(p)).days <= 120]
    return previous


def cashflow_evidence(source, anchor):
    fields = source['fields'].get('cashflow', {})
    cfo = fields.get('OperatingCashFlow', {})
    capex = fields.get('CapitalExpenditure', {})
    # Use the newest disclosed flow periods, including incomplete periods; never cherry-pick four older ones.
    ends = sorted(disclosed_ends(source, anchor.isoformat()), reverse=True)
    current = bool(ends) and (anchor - date.fromisoformat(ends[0])).days <= profile()['max_financial_period_age_days']
    cells = {end: {'OperatingCashFlow': cfo.get(end), 'CapitalExpenditure': capex.get(end)} for end in ends[:4]}
    aligned = len(cells) == 4
    for i, (end, cell) in enumerate(cells.items()):
        if not all(cell.values()) or not aligned_quarter(list(cell.values()), end, prior_quarter_ends(ends, i)):
            aligned = False
    return {'recent_four_consecutive_cashflow_quarters': bool(current and aligned),
            'periods': cells}


def issue_counts(source):
    counts = Counter((r['field'], r['reason']) for r in source.get('issues', []))
    return [{'field': field, 'reason': reason, 'periods': n} for (field, reason), n in sorted(counts.items())]


def probe(summary, identities, source, cutoff):
    anchor = completed_anchor(summary, cutoff)
    require(timestamp(identities.available_at) <= timestamp(cutoff), 'SEC_IDENTITY_AFTER_CUTOFF')
    requested = provider_gaps(summary)
    rows = []
    for symbol, gaps in sorted(requested.items()):
        cik, reason = identities.resolve({'symbol': symbol})
        audit = {'symbol': symbol, 'yahoo_empty_components': gaps, 'cik': cik, 'identity_issue': reason}
        if cik:
            try:
                evidence = source.read(cik, cutoff)
            except ValueError as exc:
                audit['source_issue'] = str(exc)
            else:
                audit['financial_fields_found'] = {k: sorted(f for f, v in evidence['fields'].get(k, {}).items() if v)
                                                   for k in gaps}
                audit['source_sha256'] = digest(evidence)
                audit['source_members'] = evidence.get('source_members', {})
                audit['field_issues'] = issue_counts(evidence)
                if 'cashflow' in gaps:
                    audit.update(cashflow_evidence(evidence, anchor))
        rows.append(audit)
    return {'status': 'FIELD_COVERAGE_ONLY', 'price_date': str(anchor), 'information_cutoff': cutoff,
            'fictional': summary.get('fictional') is True,
            'universe_security_rows_in_summary': summary.get('universe_symbols'), 'empty_statement_tickers': len(rows),
            'resolved_ciks': len({r['cik'] for r in rows if r['cik']}),
            'tickers_with_cashflow_gap': sum('cashflow' in r['yahoo_empty_components'] for r in rows),
            'ciks_with_four_recent_quarters_of_both_cashflow_fields': len({
                r['cik'] for r in rows if r.get('recent_four_consecutive_cashflow_quarters')}),
            'additional_scored_unique_issuers': None,
            'ranking_status': 'FROZEN_FULL_VQM_SNAPSHOT_REQUIRED', 'rows': rows,
            'limitation': 'A matched filing identifier or recovered cash-flow period is field evidence. '
                          'Issuer eligibility, frozen share classes, other inputs and peer ranks require the original full snapshot.'}

