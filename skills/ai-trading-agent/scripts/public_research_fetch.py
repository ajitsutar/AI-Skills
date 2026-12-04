"""Fresh public-data acquisition for the public VQM research queue. No broker.

Every run gets a new output directory. Provider data are research proxies, not
point-in-time audited financials. Never reuse another model's data for a test of
independent acquisition. A supplied universe JSON supports other equity universes.
Unspecified universes cover U.S. exchange-listed stocks, including listed ADRs.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import importlib.metadata
import hashlib
import io
import json
import copy
import os
from pathlib import Path
import threading
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from research_calendar import research_zone

from public_research import (digest, profile, incomplete_components, legacy_store_lock_failure,
                             history as validate_history, number, positive, nonnegative)
from listed_universe import DIRECTORIES, build_universe
from trading_calendar import sessions, completed_xnys_window
from incremental_research import PartialFetch
from research_data_store import Store, StoreLockError

_request_lock = threading.Lock()
_next_request = 0.0
_provider_paused = False


class NetworkPolicyError(RuntimeError):
    """A declared run boundary, not a retryable provider failure."""


def installed_version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def network_mode():
    """Unset preserves existing acquisition behavior; explicit values fail closed."""
    mode = os.environ.get('AI_TRADING_NETWORK_MODE', 'online')
    if mode not in {'online', 'offline'}:
        raise NetworkPolicyError('INVALID_NETWORK_MODE: expected online or offline')
    return mode


def require_network():
    if network_mode() == 'offline':
        raise NetworkPolicyError('NETWORK_DISABLED_BY_RUN_CONTRACT')


def network_get(url, **kwargs):
    require_network()
    import requests
    return requests.get(url, **kwargs)


def request_call(call):
    """Bound rate-limited retries; never rotate accounts, proxies or identities."""
    require_network()
    global _next_request, _provider_paused
    for attempt in range(2):
        # Grant a slot only when it is due. Another worker can extend the
        # cooldown or pause the provider while this caller is asleep.
        while True:
            with _request_lock:
                if _provider_paused:
                    raise RuntimeError('PROVIDER_PAUSED_AFTER_REPEATED_RATE_LIMIT; resume later')
                current = time.monotonic()
                wait = max(0, _next_request - current)
                if not wait:
                    _next_request = current + .2
                    break
            time.sleep(wait)
        try:
            require_network()
            return call()
        except Exception as exc:
            if 'RateLimit' not in type(exc).__name__ and 'Too Many Requests' not in str(exc):
                raise
            with _request_lock:
                _next_request = max(_next_request, time.monotonic() + 60)
                if attempt:
                    _provider_paused = True
            if attempt:
                raise


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    with path.open('x', encoding='utf-8') as output:
        json.dump(value, output, indent=2, allow_nan=False)


def frame(value, price=False):
    if value is None or value.empty:
        return {'index': [], 'columns': [], 'data': []}
    value = value.copy()
    if price:
        value.index = value.index.strftime('%Y-%m-%d')
    else:
        value.columns = [v.date().isoformat() if hasattr(v, 'date') else str(v) for v in value.columns]
    return json.loads(value.to_json(orient='split'))


def xlsx_rows(raw):
    """Read cell values only from the first workbook sheet; no macro execution."""
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with ZipFile(io.BytesIO(raw)) as archive:
        strings = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            tree = ET.fromstring(archive.read('xl/sharedStrings.xml'))
            strings = [''.join(x.itertext()) for x in tree.findall('m:si', ns)]
        tree = ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
        rows = []
        for row in tree.findall('.//m:row', ns):
            values = {}
            for cell in row.findall('m:c', ns):
                key = ''.join(c for c in cell.attrib['r'] if c.isalpha())
                value = cell.find('m:v', ns)
                text = value.text if value is not None else ''
                if cell.attrib.get('t') == 's':
                    text = strings[int(text)]
                elif cell.attrib.get('t') == 'inlineStr':
                    text = ''.join(cell.find('m:is', ns).itertext())
                values[key] = text
            rows.append(values)
        return rows


def universe_spec(preset=None, supplied=None):
    if preset and supplied:
        raise ValueError('CHOOSE_PRESET_OR_CUSTOM_UNIVERSE')
    if supplied:
        data = json.loads(supplied.read_text(encoding='utf-8-sig'))
        return {'kind': 'custom', 'input_sha256': digest(data)}
    return {'kind': 'preset', 'name': preset or 'us-listed'}


def acquire_universe(folder, supplied=None, preset=None, price_date=None):
    network_mode()  # Invalid run declarations also reject otherwise-local work.
    if supplied is None:
        require_network()
    spec = universe_spec(preset, supplied)
    if supplied:
        data = json.loads(supplied.read_text(encoding='utf-8-sig'))
        # Explicit input format: {universe_id, source, rows:[{symbol,issuer_id,name}]}.
        rows = data['rows']
        evidence = {'source': data['source'], 'input_sha256': digest(data), 'retrieved_at': now(),
                    'universe_id': data['universe_id'], 'source_type': 'user_supplied_dated_universe'}
    elif spec['name'] == 'us-listed':
        if not price_date:
            raise ValueError('PRICE_DATE_REQUIRED_FOR_DIRECTORY_FRESHNESS')
        documents = {}
        for kind, url in DIRECTORIES.items():
            response = network_get(url, timeout=40); response.raise_for_status()
            documents[kind] = response.content
            (folder / (kind + '.txt')).write_bytes(response.content)
        listing = build_universe(documents, price_date,
            datetime.now(research_zone('America/New_York')).date().isoformat())
        rows, evidence = listing['rows'], listing['evidence']
        evidence['retrieved_at'] = now()
    elif spec['name'] == 'sp500':
        import pandas as pd
        url = 'https://stockanalysis.com/list/sp-500-stocks/'
        response = network_get(url, timeout=40); response.raise_for_status()
        (folder / 'constituents.html').write_bytes(response.content)
        tables = pd.read_html(io.StringIO(response.text))
        candidates = [t for t in tables if 'Symbol' in t.columns and 'Company Name' in t.columns]
        if len(candidates) != 1:
            raise ValueError('Constituent table schema changed; do not guess')
        rows = [{'symbol': str(r['Symbol']), 'name': str(r['Company Name']),
                 'issuer_id': 'name:' + ' '.join(str(r['Company Name']).casefold().split())}
                for r in candidates[0].to_dict(orient='records')]
        if not 450 <= len(rows) <= 550:
            raise ValueError('Unexpected S&P universe size; review membership source')
        evidence = {'source': url, 'retrieved_at': now(), 'source_type': 'dated_vendor_constituents',
            'universe_id': 'SP500', 'content_sha256': hashlib.sha256(response.content).hexdigest(),
            'issuer_identity_basis': 'Exact normalized constituent company name, not an SEC-certified identifier'}
        spy_url = 'https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx'
        try:
            response = network_get(spy_url, timeout=40); response.raise_for_status()
            (folder / 'spy-holdings.xlsx').write_bytes(response.content)
            records = xlsx_rows(response.content)
            headers = [r for r in records if 'Ticker' in r.values()]
            if len(headers) != 1:
                raise ValueError('SPY Ticker header missing or ambiguous')
            column = next(k for k, v in headers[0].items() if v == 'Ticker')
            header_index = records.index(headers[0])
            tickers = {r[column].strip().replace('-', '.') for r in records[header_index + 1:]
                       if r.get(column, '').strip() and r[column].strip() not in {'-', 'USD'}
                       and len(r[column]) <= 12}
            observed = {r['symbol'].replace('-', '.') for r in rows}
            evidence['fund_proxy_check'] = {'source': spy_url, 'retrieved_at': now(),
                'missing_from_fund': sorted(observed - tickers), 'fund_extras': sorted(tickers - observed),
                'header_metadata': records[:header_index],
                'note': 'SPY is a fund proxy. Residuals, cash and effective membership changes need explicit review; differences never silently change the universe.'}
        except NetworkPolicyError:
            raise
        except Exception as exc:
            evidence['fund_proxy_check'] = {'source': spy_url, 'status': 'UNAVAILABLE', 'error': str(exc)}
    else:
        raise ValueError('UNKNOWN_UNIVERSE_PRESET:' + str(spec))
    symbols = [r['symbol'] for r in rows]
    if len(set(symbols)) != len(symbols) or not rows or any(not r.get('issuer_id') for r in rows):
        raise ValueError('Unique securities and nonempty issuer IDs required')
    data = {'rows': sorted(rows, key=lambda r: r['symbol']), 'evidence': evidence}
    save(folder / 'universe.json', data)
    return data


def history_ineligibility(row, grid):
    """Retain only the scorer's exact terminal exclusion, never transport failure."""
    value = row.get('history', {})
    if (not grid or not isinstance(value, dict)
            or not all(value.get(k) for k in ('index', 'columns', 'data'))
            or any(e.get('component') == 'history' for e in row.get('errors', []))):
        return None
    required = [session['date'] for session in grid]
    try:
        # A short but broken frame is an acquisition-quality problem, not proof
        # that the issuer lacks the required history. Validate every present
        # price row before relying on the native missing-session exclusion.
        present = validate_history(value, [])
        if not {'Close', 'Adj Close', 'Volume'}.issubset(value['columns']):
            return None
        for prices in present.values():
            positive(number(prices['Close']), 'Close')
            positive(number(prices['Adj Close']), 'Adj Close')
            nonnegative(number(prices['Volume']), 'Volume')
        history_sha256 = digest(value)
    except (ValueError, ArithmeticError, KeyError, TypeError):
        return None
    try:
        validate_history(value, required)
    except ValueError as exc:
        if str(exc) == 'MISSING_HISTORY_SESSIONS':
            return {'reason': str(exc), 'validator': 'public_research.history',
                    'profile_sha256': digest(profile()),
                    'required_session_dates': required,
                    'required_session_dates_sha256': digest(required),
                    'history_sha256': history_sha256, 'checked_at': now(),
                    'meaning': 'Successful nonempty history fails the frozen profile session grid; no statement value can repair this exclusion.'}
    except (KeyError, TypeError):
        pass
    return None


def fetch_row(identity, grid, folder, prior=None, reusable=None, source_checks=None,
              history_first=False, component_store=None, contract_vintage=None):
    require_network()
    import yfinance as yf
    symbol = identity['symbol']
    provider_symbol = identity.get('provider_symbol', symbol.replace('.', '-'))
    # Safe filenames even for a listed issuer named CON, AUX or another Windows device.
    import re
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.\-]{0,39}', provider_symbol):
        raise ValueError('PROVIDER_SYMBOL_MAPPING_UNRESOLVED:' + symbol)
    result = copy.deepcopy(prior) if prior else {**identity, 'provider_symbol': provider_symbol, 'retrieved_at': now(),
        'source': 'https://finance.yahoo.com/quote/' + provider_symbol + '/', 'errors': []}
    needed = incomplete_components(result) if prior else None
    result['errors'] = [e for e in result['errors'] if e['component'] not in
                       {'info', 'income', 'balance', 'cashflow', 'history'}]
    ticker = yf.Ticker(provider_symbol)
    components = (
        ('info', ticker.get_info),
        ('income', lambda: frame(ticker.get_income_stmt(freq='quarterly'))),
        ('balance', lambda: frame(ticker.get_balance_sheet(freq='quarterly'))),
        ('cashflow', lambda: frame(ticker.get_cash_flow(freq='quarterly'))),
        ('history', lambda: frame(ticker.history(start=grid[0]['date'],
            end=(datetime.fromisoformat(grid[-1]['date']) + timedelta(days=1)).date().isoformat(),
            auto_adjust=False, repair=False, actions=True, raise_errors=True, timeout=20), price=True)),
    )
    if history_first:
        components = (components[0], components[4], *components[1:4])
        result.pop('history_ineligibility', None)
    for key, call in components:
        if (reusable and key in reusable
                and (not result.get('info', {}).get('financialCurrency')
                     or result['info']['financialCurrency'] ==
                     reusable[key]['source_check']['metadata']['currency'])):
            retained = reusable[key]
            result[key] = retained['value']
            result.setdefault('component_retrieved_at', {})[key] = retained['retrieved_at']
            result.setdefault('component_source_checks', {})[key] = retained['source_check']
            result.setdefault('component_acquisition', {})[key] = retained['provenance']
            continue
        if needed is not None and key not in needed:
            continue
        if history_first and key in {'income', 'balance', 'cashflow'}:
            proof = history_ineligibility(result, grid)
            if proof:
                result['history_ineligibility'] = proof
                result[key] = {'index': [], 'columns': [], 'data': []}
                # A skipped request is neither a provider failure nor a current
                # statement observation. Previously successful/reusable data
                # were preserved by the branches above.
                for field in ('component_retrieved_at', 'component_source_checks'):
                    result.get(field, {}).pop(key, None)
                result.setdefault('component_acquisition', {})[key] = {
                    'acquisition': 'not_requested', 'reason': 'HISTORY_INELIGIBLE',
                    'native_reason': proof['reason'],
                    'eligibility_receipt': '/history_ineligibility'}
                continue
        try:
            captured = None
            component_recovered = False
            if component_store is None:
                value = request_call(call)
            else:
                if not contract_vintage:
                    raise ValueError('COMPONENT_STORE_REQUIRES_FROZEN_CONTRACT')
                request = {'provider': 'yfinance', 'security_id': identity['issuer_id'] + '|' + symbol,
                    'provider_symbol': provider_symbol, 'identity': identity, 'component': key,
                    'start': grid[0]['date'] if key == 'history' else 'not_applicable',
                    'end': grid[-1]['date'] if key == 'history' else 'not_applicable',
                    'adjustment': 'auto_adjust=False;repair=False;actions=True' if key == 'history' else 'provider_representation',
                    'schema_version': 'yfinance-component-v1', 'parser_version': 'public-fetch-component-v1',
                    'fields': [key], 'source_role': 'provider_decoded_representation_not_HTTP_wire_bytes',
                    'vintage': contract_vintage}
                from research_data_store import validate_request
                component_recovered = component_store.path('records/' + validate_request(request) + '.json').exists()
                def capture_component():
                    # yfinance materializes the response; this is a durable decoded
                    # checkpoint, not a claim of streaming Yahoo HTTP wire bytes.
                    response_value = request_call(call)
                    if key != 'info' and not response_value.get('index'):
                        raise ValueError('EMPTY_PROVIDER_RESPONSE:' + key)
                    yield from (s.encode('utf-8') for s in json.JSONEncoder(allow_nan=False).iterencode(response_value))
                captured = component_store.capture(request, capture_component, resume=True)
                value = json.loads(component_store.read_bytes(captured))
            if key != 'info' and not value.get('index'):
                raise ValueError('EMPTY_PROVIDER_RESPONSE:' + key)
            if key == 'info':
                allowed = ('currency', 'financialCurrency', 'marketCap', 'enterpriseValue',
                    'regularMarketPrice', 'regularMarketTime', 'sector', 'industry', 'forwardPE', 'quoteType',
                    'debtToEquity', 'revenueGrowth', 'revenueQuarterlyGrowth')
                value = {k: value.get(k) for k in allowed}
                result.update(sector=value.get('sector'), industry=value.get('industry'))
                if (result.get('security_type') == 'unresolved_security_type'
                        and result.get('provider_equity_resolution_allowed') is True
                        and value.get('quoteType') == 'EQUITY'):
                    result['directory_security_type'] = result['security_type']
                    result['security_type'] = 'provider_confirmed_equity'
                    result['security_type_basis'] = 'Yahoo EQUITY confirmation; common/ADR subtype and issuer identity still need primary review'
            result[key] = value
            result.setdefault('component_retrieved_at', {})[key] = captured['retrieved_at'] if captured else now()
            result.setdefault('component_acquisition', {})[key] = {
                'acquisition': 'same_contract_component_resume' if component_recovered else 'fresh_network_pull'}
            if captured:
                result['component_acquisition'][key].update(
                    capture_request_id=captured['request_id'], capture_raw_sha256=captured['raw_sha256'],
                    source_role=captured['request']['source_role'])
        except (NetworkPolicyError, StoreLockError):
            raise
        except Exception as exc:
            result['errors'].append({'component': key, 'error': type(exc).__name__ + ':' + str(exc)})
            result[key] = {} if key == 'info' else {'index': [], 'columns': [], 'data': []}
    result['completed_at'] = now()
    if source_checks:
        source_checks.attach_current_checks(result, result['completed_at'])
    save(folder / 'raw' / ('security-' + provider_symbol + '.json'), result)
    return result


def recover_checkpoints(folder, universe):
    prior, corrupt = {}, []
    for raw_folder in [folder / 'raw'] + sorted(folder.glob('retry-*/raw')):
        for path in sorted(raw_folder.glob('*.json')):
            try:
                row = json.loads(path.read_text(encoding='utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError):
                # An interrupted write is retained as evidence and fetched anew.
                corrupt.append({'path': str(path.relative_to(folder)),
                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
                continue
            prior[row['symbol']] = row
    identities = {r['symbol']: r for r in universe['rows']}
    if any(s not in identities or r.get('issuer_id') != identities[s]['issuer_id'] for s, r in prior.items()):
        raise ValueError('RESUME_CHECKPOINT_UNIVERSE_MISMATCH')
    return prior, corrupt


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--decision-at', required=True, help='Timezone-bearing research decision timestamp')
    parser.add_argument('--hold', required=True, help='Explicit holding-period descriptor, e.g. P1Y; no fixed maximum')
    parser.add_argument('--prompt-file', type=Path, required=True)
    universe_args = parser.add_mutually_exclusive_group()
    universe_args.add_argument('--universe', type=Path, help='Explicit dated custom universe JSON')
    universe_args.add_argument('--universe-preset', choices=('us-listed', 'sp500'),
        help='Default for a new run: us-listed. An omitted selection on resume retains the frozen universe.')
    parser.add_argument('--universe-only', action='store_true', help='Freeze and audit membership; presets still require network. No price/financial screen. Supplied local universe or membership-only resume can run offline.')
    parser.add_argument('--resume', action='store_true', help='Retry failed components of this run, preserving old snapshots')
    parser.add_argument('--partial-fetch', action='store_true', help='Opt in to source-checked statement reuse from an explicit sealed bundle; full fetch remains default')
    parser.add_argument('--reuse-from', type=Path, help='Explicit portable parent research-library root; no hidden cache discovery')
    parser.add_argument('--reuse-manifest', type=Path, help='Sealed research_memory manifest covering exactly one parent snapshot and its source-index evidence')
    parser.add_argument('--freshness-receipt', type=Path, help='Current source-index observations; can also bind source checks during a full fetch')
    parser.add_argument('--history-first', action='store_true',
        help='Opt in to fetching info/full history before statements; skip fresh statements only for the native missing-session exclusion, retaining all universe members')
    parser.add_argument('--component-store', action='store_true',
        help='Durably gzip each decoded provider component under the explicit output root; same-contract resume avoids refetch after later processing fails')
    parser.add_argument('--legacy-writers-stopped', action='store_true',
        help='For component-store resume: confirm all older collectors using this store have stopped, allowing recovery of eligible old ownerless locks')
    parser.add_argument('--min-free-bytes', type=int, default=256 * 1024 * 1024,
        help='Reserve for optional component storage; no automatic drive fallback')
    parser.add_argument('--max-component-bytes', type=int, default=512 * 1024 * 1024)
    parser.add_argument('--workers', type=int, default=4, choices=range(1, 5))
    return parser


def resume_code_transition(original, current):
    """Accept the exact reviewed store-recovery repair without changing the frozen store identity."""
    old = original.get('acquisition_code_sha256')
    if old is None and 'acquisition_code_sha256' not in original:
        return None  # Historical contracts predate acquisition-code recording.
    if old == current:
        return None
    spec = Path(__file__).resolve().parents[1] / 'profiles/component-store-resume-compatibility.json'
    transition = json.loads(spec.read_text(encoding='utf-8'))
    if old == transition['to'] and current == transition['portable_to']:
        return {'reason': 'REVIEWED_RESEARCH_PORTABILITY', 'from': old, 'to': current}
    if original.get('component_store') is True and old == transition['from'] and current in (transition['to'], transition['portable_to']):
        return {'reason': 'REVIEWED_COMPONENT_STORE_RECOVERY', 'from': old, 'to': current}
    raise ValueError('RESUME_ACQUISITION_CODE_MISMATCH: use saved collector or start a new run')


def main():
    args = argument_parser().parse_args()
    mode = network_mode()
    if not args.universe_only or (not args.resume and args.universe is None):
        require_network()  # Before directories, calendars, contracts or providers.
    if args.resume and (args.partial_fetch or args.reuse_from or args.reuse_manifest or args.freshness_receipt):
        raise ValueError('RESUME_AND_NEW_RUN_SOURCE_CHECKS_ARE_DISTINCT')
    if args.legacy_writers_stopped and not (args.resume and args.component_store and not args.universe_only):
        raise ValueError('LEGACY_WRITERS_CONFIRMATION_REQUIRES_COMPONENT_STORE_RESUME')
    if not args.partial_fetch and (args.reuse_from or args.reuse_manifest):
        raise ValueError('PARENT_REUSE_REQUIRES_EXPLICIT_PARTIAL_FETCH')
    decision = datetime.fromisoformat(args.decision_at.replace('Z', '+00:00'))
    if decision.tzinfo is None:
        raise ValueError('decision-at needs timezone')
    if not args.hold.strip():
        raise ValueError('Holding period required')
    folder = args.output.resolve()
    if not args.resume:
        folder.mkdir(parents=True, exist_ok=False)
        (folder / 'raw').mkdir()
    grid = completed_xnys_window(decision, sessions)
    prompt = args.prompt_file.read_text(encoding='utf-8-sig').strip()
    contract = {'profile': profile(), 'profile_sha256': digest(profile()), 'defined_at': now(),
        'acquisition_code_sha256': {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for name in ('public_research_fetch.py', 'listed_universe.py', 'incremental_research.py',
                         'public_research.py', 'research_data_store.py', 'store_locking.py',
                         'trading_calendar.py', 'research_calendar.py')},
        'decision_at': args.decision_at, 'price_date': grid[-1]['date'], 'prompt': prompt,
        'prompt_sha256': digest(prompt), 'hold': args.hold, 'acquisition': 'independent_fresh_network_pull',
        'network_mode': mode,
        'universe_selection': universe_spec(args.universe_preset, args.universe),
        'historical_information_certified': False,
        'collection_mode': 'history_first' if args.history_first else 'full_financial',
        'component_store': bool(args.component_store),
        'timing_note': 'Prices are frozen to the last completed session. Financial/provider facts are obtained now; historical publication and restatement timing are not certified. This is not a point-in-time backtest.'}
    if args.universe_only and args.universe is not None:
        contract['acquisition'] = 'supplied_local_universe_only'
        contract['timing_note'] = 'Supplied membership bytes only; no price or financial acquisition. The calendar date does not verify membership freshness.'
    prior = {}
    output_folder = folder
    attempt_context = {'network_mode': mode,
        'requested_scope': 'membership_only' if args.universe_only else 'prices_and_financials',
        'acquisition': ('retained_membership_only' if args.universe_only else 'resume_missing_price_financial_components')
                       if args.resume else contract['acquisition'],
        'scope_is_request_not_proof_of_network_calls': True}
    if args.resume:
        old_contract = json.loads((folder / 'contract-before-fetch.json').read_text(encoding='utf-8'))
        if old_contract.get('collection_mode', 'full_financial') != contract['collection_mode']:
            raise ValueError('RESUME_CONTRACT_MISMATCH:collection_mode')
        if old_contract.get('component_store', False) != contract['component_store']:
            raise ValueError('RESUME_CONTRACT_MISMATCH:component_store')
        transition = resume_code_transition(old_contract, contract['acquisition_code_sha256'])
        if transition:
            attempt_context['collector_code_transition'] = transition
        for key in ('profile_sha256', 'price_date', 'prompt_sha256', 'hold'):
            if old_contract[key] != contract[key]:
                raise ValueError('RESUME_CONTRACT_MISMATCH:' + key)
        if args.universe is not None or args.universe_preset is not None:
            if old_contract.get('universe_selection') != contract['universe_selection']:
                raise ValueError('RESUME_CONTRACT_MISMATCH:universe_selection')
        contract = old_contract
        universe = json.loads((folder / 'universe.json').read_text(encoding='utf-8'))
        # Recover finished per-security checkpoints even if a long collection was interrupted.
        prior, corrupt = recover_checkpoints(folder, universe)
        if contract.get('component_store'):
            attempt_context['prior_store_lock_failure_securities'] = sum(
                legacy_store_lock_failure(row) is not None for row in prior.values())
        attempt = len(list(folder.glob('retry-*'))) + 1
        output_folder = folder / ('retry-%03d' % attempt)
        output_folder.mkdir(exist_ok=False); (output_folder / 'raw').mkdir()
        attempt_context['original_contract_sha256'] = digest(contract)
        save(output_folder / 'resume-receipt.json', {'started_at': now(), 'prior_checkpoints_sha256': digest(prior),
            'corrupt_checkpoints_retained': corrupt,
            'contract_sha256': digest(contract), 'attempt': attempt_context,
            'scope': 'Retained membership only; no provider acquisition' if args.universe_only else
                     'Only missing or failed acquisition components; no ranking-based retries'})
    else:
        if args.partial_fetch:
            contract['acquisition'] = 'explicit_optional_partial_fetch'
        attempt_context['acquisition'] = contract['acquisition']
        save(folder / 'contract-before-fetch.json', contract)
        universe = acquire_universe(folder, args.universe, args.universe_preset, grid[-1]['date'])
    print('Universe', len(universe['rows']), 'securities; close', grid[-1]['date'], flush=True)
    if args.universe_only:
        print('MEMBERSHIP_ONLY: no financial/price screen performed', flush=True)
        return
    rows = []
    checks = None
    component_store = None
    if args.component_store:
        component_store = Store(folder / 'component-store', 'public-research-fetch:' + digest(contract),
            create=not (folder / 'component-store').exists(), min_free_bytes=args.min_free_bytes,
            max_capture_bytes=args.max_component_bytes, legacy_writers_stopped=args.legacy_writers_stopped)
    if args.partial_fetch or args.freshness_receipt:
        checks = PartialFetch(args.reuse_from, args.reuse_manifest, args.freshness_receipt,
                              output_folder, args.decision_at,
                              baseline_only=not args.partial_fetch)
    with ExitStack() as resources:
        if component_store is not None:
            def report_lock_recovery():
                recovery = component_store.recovery_summary()
                attempt_context['component_store_lock_recovery'] = recovery
                save(output_folder / 'component-store-lock-recovery.json', recovery)
                print('Component store locks reclaimed:', recovery['count'], json.dumps(recovery['keys']), flush=True)
            resources.callback(report_lock_recovery)
        pool = resources.enter_context(ThreadPoolExecutor(max_workers=args.workers))
        futures = []
        for identity in universe['rows']:
            old = prior.get(identity['symbol'])
            if old is not None and not incomplete_components(old):
                rows.append(old)
            else:
                reusable = checks.choose(identity, contract['profile_sha256'], now()) if args.partial_fetch else None
                futures.append(pool.submit(fetch_row, identity, grid, output_folder, old,
                                           reusable, checks, args.history_first, component_store, digest(contract)))
        try:
            for future in as_completed(futures):
                rows.append(future.result())
                if len(rows) % 25 == 0 or len(rows) == len(universe['rows']):
                    print('Acquired', len(rows), '/', len(universe['rows']), flush=True)
        except StoreLockError as exc:
            for pending in futures:
                pending.cancel()
            save(output_folder / 'component-store-blocked.json', {
                'status': 'BLOCKED', 'observed_at': now(), 'error_type': type(exc).__name__,
                'reason': str(exc), 'contract_sha256': digest(contract)})
            raise
    attempt_context['provider_jobs_submitted'] = len(futures)
    attempt_context['complete_checkpoints_reused'] = len(universe['rows']) - len(futures)
    snapshot = {'schema_version': 1, 'profile_sha256': contract['profile_sha256'],
        'price_date': grid[-1]['date'], 'session_dates': [s['date'] for s in grid],
        'mandate': {'universe': universe['evidence']['universe_id'], 'hold': args.hold,
                    'prompt_sha256': contract['prompt_sha256']},
        'contract': contract, 'contract_role': 'frozen_original_research_contract',
        'acquisition_attempt': attempt_context, 'universe_evidence': universe['evidence'],
        'universe_symbols': sorted(r['symbol'] for r in rows), 'rows': sorted(rows, key=lambda r: r['symbol']),
        'completed_at': now(), 'dependencies': {n: version
            for n in ('yfinance', 'pandas', 'exchange_calendars') if (version := installed_version(n)) is not None}}
    if checks:
        acquisition_receipt = checks.receipt(rows)
        observed = {row['symbol']: row for row in rows}
        not_requested = 0
        for decision in acquisition_receipt['rows']:
            row = observed.get(decision['symbol'], {})
            for component in ('income', 'balance', 'cashflow'):
                mode = row.get('component_acquisition', {}).get(component, {})
                if (mode.get('acquisition') == 'not_requested'
                        and mode.get('reason') == 'HISTORY_INELIGIBLE'):
                    decision['components'][component] = 'NOT_REQUESTED:HISTORY_INELIGIBLE'
                    not_requested += 1
        acquisition_receipt['not_requested_statement_components'] = not_requested
        acquisition_receipt['collection_mode'] = contract.get('collection_mode', 'full_financial')
        save(output_folder / 'partial-fetch-receipt.json', acquisition_receipt)
        snapshot['partial_fetch'] = acquisition_receipt
    snapshot['essential_acquisition_errors'] = sum(any(e['component'] in
        {'info', 'income', 'balance', 'cashflow', 'history'} for e in r['errors']) for r in rows)
    save(output_folder / 'snapshot.json', snapshot)
    print('Saved snapshot; no ranking viewed during acquisition:', digest(snapshot), flush=True)


if __name__ == '__main__':
    main()
