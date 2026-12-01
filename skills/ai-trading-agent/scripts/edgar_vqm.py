"""Rank a frozen public VQM snapshot with optional SEC financial statement gap filling."""
import argparse
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import tempfile

from edgar_vqm_coverage import (FINANCIALS, TickerIdentities, aligned_quarter, completed_anchor,
                                disclosed_ends, issue_counts, prior_quarter_ends, probe)
from price_audit import timestamp
from public_research import (ROOT, adapter, calculate, digest, incomplete_components, profile,
                             require, table)


SOURCE_POLICY = ROOT / 'profiles/public-vqm-edgar-fallback-v1.json'
CORPORATE = {'income': ('NetIncome', 'OperatingIncome'), 'cashflow': ('OperatingCashFlow', 'CapitalExpenditure'),
             'balance': ('TotalAssets', 'CashAndCashEquivalents', 'TotalDebt')}
FINANCIAL = {'income': ('NetIncomeCommonStockholders',), 'cashflow': (),
             'balance': ('TotalAssets', 'CommonStockEquity', 'TotalDebt')}
EMPTY = {'index': [], 'columns': [], 'data': []}


def overlay(row, evidence, price_date, components):
    """Fill only missing used cells. Rebuild changed tables without editing the original snapshot."""
    kind = adapter(row)
    if kind in ('bank', 'equity_reit'):
        return row, []
    needed = CORPORATE if kind == 'corporate' else FINANCIAL
    fields = evidence['fields']
    tables = {k: table(row[k] if row.get(k) is not None else EMPTY) for k in FINANCIALS}
    old_periods = {d for values in tables['income'].values() for d in values if d <= price_date}
    known_periods = sorted(old_periods | disclosed_ends(evidence, price_date), reverse=True)
    periods = known_periods[:4]
    if not periods:
        return row, []
    end = date.fromisoformat(periods[0])
    # A fiscal period ending on leap day maps to the previous February's final day.
    prior_target = date(end.year - 1, end.month, min(end.day, monthrange(end.year - 1, end.month)[1]))
    bounds = {d for values in tables['balance'].values() for d in values}
    tolerance = profile()['prior_balance_tolerance_days']
    def possible(dates):
        return sorted((d for d in dates if abs((date.fromisoformat(d) - prior_target).days) <= tolerance),
                      key=lambda d: (abs((date.fromisoformat(d) - prior_target).days), d))
    prior_field = 'TotalAssets' if kind == 'corporate' else 'CommonStockEquity'
    priors = possible(bounds) or possible(fields.get('balance', {}).get(prior_field, {}))
    duration_series = [fields.get(section, {}).get(field, {}) for section in ('income', 'cashflow')
                       for field in needed[section]]
    aligned = set()
    for i, day in enumerate(periods):
        legs = [series[day] for series in duration_series if day in series]
        preceding = prior_quarter_ends(known_periods, i)
        if i == 3:
            preceding.extend(priors[:1])
        if aligned_quarter(legs, day, preceding):
            aligned.add(day)
    patched = dict(row)
    inserts = []
    for component in FINANCIALS:
        if component not in components:
            continue
        updated = tables[component]
        changes = []
        for key in needed[component]:
            values = updated.get(key, {})
            dates = periods
            if component == 'balance':
                dates = [periods[0]] + (priors[:1] if key == prior_field else [])
            for day in dates:
                if values.get(day) is not None:
                    continue
                fact = fields.get(component, {}).get(key, {}).get(day)
                if fact is None:
                    continue
                if component != 'balance' and day not in aligned:
                    continue
                if key not in updated:
                    updated[key] = values
                values[day] = fact['value']
                changes.append({'component': component, 'field': key, 'period_end': day, 'fact': fact})
        if changes:
            dates = sorted({d for values in updated.values() for d in values}, reverse=True)
            patched[component] = {'columns': dates, 'index': list(updated),
                                  'data': [[v.get(d) for d in dates] for v in updated.values()]}
            inserts.extend(changes)
    if inserts:
        # The native scorer reads quarter ends from its income table. A known
        # newer fiscal period cannot silently disappear if its income legs failed.
        final_periods = sorted({str(d)[:10] for d in patched['income']['columns'] if str(d)[:10] <= price_date},
                               reverse=True)
        if final_periods[:4] != periods:
            raise ValueError('FISCAL_PERIODS_INCOMPLETE_FOR_NATIVE_RANK')
    return patched, inserts


def queue_by_issuer(result):
    return {r['issuer_id']: r for r in result['review_queue']}


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def original(document, count, historical_scorer=None):
    if 'input' not in document:
        require(historical_scorer is None, 'HISTORICAL_SCORER_REQUIRES_BUNDLE')
        return document, calculate(document, count if count is not None else 10)
    snapshot = document['input']
    require(document.get('schema_version') == 1 and document.get('input_sha256') == digest(snapshot)
            and document.get('result_sha256') == digest(document['result']), 'FROZEN_BUNDLE_HASH_MISMATCH')
    scorer_path = historical_scorer or Path(__file__).with_name('public_research.py')
    # Bind original scorer bytes for old bundles without ever importing or executing supplied code.
    scorer = scorer_path.read_bytes().replace(b'\r\n', b'\n')
    require(hashlib.sha256(scorer).hexdigest() == document.get('scorer_sha256'), 'FROZEN_SCORER_VERSION_MISMATCH')
    retained_count = document['result']['requested_count']
    require(count is None or count == retained_count, 'FROZEN_REQUESTED_COUNT_MISMATCH')
    replay = calculate(snapshot, retained_count)
    require(replay == document['result'], 'FROZEN_BASELINE_REPLAY_MISMATCH')
    return snapshot, replay


def empty_statements(row):
    empty = set()
    for key in FINANCIALS:
        errors = [e.get('error') for e in row.get('errors', []) if e.get('component') == key]
        value = row.get(key)
        if (value is None and errors) or (isinstance(value, dict) and not any(value.get(k) for k in ('index', 'columns', 'data'))):
            if row.get('component_acquisition', {}).get(key, {}).get('acquisition') == 'not_requested':
                continue
            if all(e in ('ValueError:EMPTY_PROVIDER_RESPONSE', 'ValueError:EMPTY_PROVIDER_RESPONSE:' + key) for e in errors):
                empty.add(key)
    return empty


def financial_target(row, original_exclusions):
    missing = incomplete_components(row).intersection(FINANCIALS)
    if missing:
        return True
    reason = original_exclusions.get(row['symbol'], '')
    return reason.startswith('INPUT:') and not reason.startswith(('INPUT:SPECIALIZED_COMPONENTS',
        'INPUT:CURRENCY_NOT_USD', 'INPUT:SECURITY_TYPE', 'INPUT:PROVIDER_EQUITY', 'INPUT:MISSING_TAXONOMY'))


def rank(document, identities, source, cutoff, count, scope='empty-statements', historical_scorer=None):
    require(count is None or type(count) is int and count > 0, 'COUNT_MUST_BE_POSITIVE_INTEGER')
    frozen = document.get('input', document)
    contract = frozen['contract']
    require(timestamp(cutoff) == timestamp(contract['decision_at']), 'FROZEN_DECISION_CUTOFF_MISMATCH')
    require(contract.get('price_date', frozen['price_date']) == frozen['price_date'], 'FROZEN_PRICE_DATE_MISMATCH')
    completed_anchor(frozen, cutoff)
    require(timestamp(identities.available_at) <= timestamp(cutoff), 'SEC_IDENTITY_AFTER_CUTOFF')
    snapshot, baseline = original(document, count, historical_scorer)
    count = baseline['requested_count']
    base_scores = queue_by_issuer(baseline)
    require(scope in ('empty-statements', 'all-statement-gaps'), 'UNKNOWN_STATEMENT_SCOPE')
    exclusions = {r['symbol']: r['reason'] for r in baseline['exclusions']}
    matches = identities.for_roster(snapshot['rows'])
    rows, audits = [], []
    for row in snapshot['rows']:
        symbol, issuer = row['symbol'], row['issuer_id']
        empty = empty_statements(row)
        components = empty if scope == 'empty-statements' else FINANCIALS
        if not components or not financial_target(row, exclusions):
            rows.append(row)
            continue
        cik, reason = matches[symbol]
        audit = {'symbol': symbol, 'issuer_id': issuer, 'cik': cik, 'identity_issue': reason,
                 'original_missing_components': sorted(incomplete_components(row)),
                 'empty_yahoo_statements': sorted(empty), 'cells_added': []}
        audits.append(audit)
        patched = row
        if cik:
            try:
                facts = source.read(cik, cutoff)
            except ValueError as exc:
                audit['source_issue'] = str(exc)
            else:
                audit['source_sha256'] = digest(facts)
                audit['source_members'] = facts.get('source_members', {})
                audit['field_issues'] = issue_counts(facts)
                audit['admissible_fields'] = {k: sorted(f for f, dates in v.items() if dates)
                                              for k,v in facts['fields'].items()}
                if issuer not in base_scores:
                    try:
                        patched, audit['cells_added'] = overlay(row, facts, snapshot['price_date'], components)
                    except (ValueError, TypeError, KeyError) as exc:
                        audit['overlay_issue'] = str(exc)
        rows.append(patched)
    # The unmodified native ranker uses its original calculation profile. This derived
    # input is internal; the published comparison carries the distinct source policy below.
    adjusted = calculate(dict(snapshot, rows=rows), count)
    after = queue_by_issuer(adjusted)
    require(set(base_scores) <= set(after), 'BASELINE_ISSUER_LOST')
    newly = sorted(after.keys() - base_scores.keys())
    by_symbol = {r['symbol']: r for r in audits}
    causes = {}
    for issuer in newly:
        symbol = after[issuer]['symbol']
        audit = by_symbol.get(symbol, {})
        changed = {x['component'] for x in audit.get('cells_added', [])}
        empty = set(audit.get('empty_yahoo_statements', []))
        if changed & empty and changed - empty:
            causes[issuer] = 'EMPTY_STATEMENTS_AND_OTHER_CELLS'
        elif changed & empty:
            causes[issuer] = 'EMPTY_STATEMENT_FILLED'
        elif changed:
            causes[issuer] = 'OTHER_STATEMENT_CELLS_FILLED'
        else:
            require(exclusions.get(symbol) == 'PEERS_BELOW_MINIMUM', 'UNEXPLAINED_NEW_SCORE')
            causes[issuer] = 'PEER_MINIMUM_AFTER_RERANK'
    symbols = defaultdict(list)
    for row in rows:
        symbols[row['issuer_id']].append(row['symbol'])
    def reasons(result):
        groups = defaultdict(list)
        for r in result['exclusions']:
            groups[r['issuer_id']].append({'symbol':r['symbol'], 'reason':r['reason']})
        return groups
    previous, current = reasons(baseline), reasons(adjusted)
    coverage = [{'issuer_id': k, 'symbols': sorted(v), 'before': base_scores.get(k), 'after': after.get(k),
                 'new_score_reason': causes.get(k),
                 'original_exclusions': previous[k], 'revised_exclusions': current[k]} for k,v in sorted(symbols.items())]
    return {'status': 'FROZEN_UNIVERSE_RERANKED', 'information_cutoff': cutoff, 'price_date': snapshot['price_date'],
            'fictional': snapshot.get('fictional') is True,
            'universe_securities': baseline['universe_securities'], 'unique_issuers': len(symbols),
            'baseline_scored_issuers': len(base_scores), 'revised_scored_issuers': len(after),
            'additional_scored_unique_issuers': len(newly), 'newly_scored_issuer_ids': newly,
            'target_scope': scope, 'newly_scored_by_reason': dict(sorted(Counter(causes.values()).items())),
            'full_universe_scored': adjusted['full_universe_scored'], 'source_audit': audits, 'issuer_coverage': coverage,
            'original_vqm_input_sha256': baseline['snapshot_sha256'], 'original_result_sha256': digest(baseline),
            'derived_calculation_input_sha256': adjusted['snapshot_sha256'], 'derived_calculation_result_sha256': digest(adjusted),
            'original_candidates': baseline['research_candidates'], 'revised_candidates': adjusted['research_candidates'],
            'previously_scored_issuers_with_rank_change': sum(base_scores[k]['rank'] != after[k]['rank'] for k in base_scores),
            'limitation': 'Applies to the frozen Yahoo roster and its original timing limitations. '
                          'SEC standard facts use the specified acceptance cutoff; a mixed-source score is a research queue only.'}


def write_new(output, report):
    """Publish a complete report to a new directory; another process cannot overwrite it."""
    output.mkdir(parents=False, exist_ok=False)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=output, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write('\n')
        target = output / 'report.json'
        require(not target.exists(), 'OUTPUT_CHANGED_DURING_WRITE')
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        if not any(output.iterdir()):
            output.rmdir()


def main(argv=None):
    from edgar_statement_facts import BulkStatements
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('rank', 'probe'))
    parser.add_argument('input', type=Path, help='Original VQM snapshot or bundle for rank; native error_rows summary for probe')
    parser.add_argument('sec_table', type=Path, help='SEC company_tickers_exchange.json known at the cutoff')
    parser.add_argument('companyfacts', type=Path)
    parser.add_argument('submissions', type=Path)
    parser.add_argument('output', type=Path, help='New private output directory')
    parser.add_argument('--identity-as-of', required=True, help='Offset timestamp of the retained identity table; must be known by cutoff')
    parser.add_argument('--cutoff', help='Required decision timestamp for a stand-alone source-coverage probe')
    parser.add_argument('--count', type=int, help='Candidate count for a raw snapshot (default 10); a bundle retains its count')
    parser.add_argument('--scope', choices=('empty-statements', 'all-statement-gaps'), default='empty-statements',
                        help='For ranking, fill empty Yahoo statements only (default), or also fill missing cells in surviving statements')
    parser.add_argument('--historical-scorer', type=Path, help='Original public_research.py bytes for an older rank bundle; never executed')
    args = parser.parse_args(argv)
    require(not args.output.exists(), 'OUTPUT_MUST_BE_NEW')
    paths = {k: getattr(args, k) for k in ('input', 'sec_table', 'companyfacts', 'submissions')}
    if args.historical_scorer:
        require(args.mode == 'rank', 'HISTORICAL_SCORER_REQUIRES_RANK_MODE')
        paths['historical_scorer'] = args.historical_scorer
    def identity(p):
        s = p.stat()
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns
    inputs = {k: identity(p) for k, p in paths.items()}
    with args.input.open(encoding='utf-8-sig') as stream:
        document = json.load(stream)
    if args.mode == 'rank':
        frozen = document.get('input', document)
        cutoff = frozen['contract']['decision_at']
        if args.cutoff:
            require(timestamp(args.cutoff) == timestamp(cutoff), 'FROZEN_DECISION_CUTOFF_MISMATCH')
    else:
        require(args.cutoff, 'PROBE_CUTOFF_REQUIRED')
        require(args.count is None and args.scope == 'empty-statements', 'RANK_OPTIONS_REQUIRE_RANK_MODE')
        cutoff = args.cutoff
    with args.sec_table.open(encoding='utf-8-sig') as stream:
        identities = TickerIdentities(json.load(stream), args.identity_as_of, cutoff)
    with BulkStatements(args.companyfacts, args.submissions) as source:
        if args.mode == 'rank':
            report = rank(document, identities, source, cutoff, args.count, args.scope, args.historical_scorer)
        else:
            report = probe(document, identities, source, cutoff)
    report['source_profile'] = json.loads(SOURCE_POLICY.read_text(encoding='utf-8'))
    report['source_profile_sha256'] = digest(report['source_profile'])
    report['calculation_profile_sha256'] = digest(profile())
    report['identity_available_at'] = args.identity_as_of
    report['source_inputs_sha256'] = {k: file_hash(p) for k, p in paths.items()}
    require(inputs == {k: identity(p) for k, p in paths.items()}, 'SOURCE_CHANGED_DURING_RUN')
    report['execution_authorized'] = False
    write_new(args.output, report)
    print(json.dumps({k:v for k,v in report.items() if k in ('status','unique_issuers','baseline_scored_issuers',
        'revised_scored_issuers','additional_scored_unique_issuers','empty_statement_tickers','resolved_ciks',
        'ciks_with_four_recent_quarters_of_both_cashflow_fields')}, indent=2))


if __name__ == '__main__':
    main()

