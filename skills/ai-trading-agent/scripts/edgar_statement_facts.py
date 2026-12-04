"""Select comparable USD statement observations from frozen SEC bulk archives."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import date, timedelta
from decimal import Decimal
from zipfile import ZipFile

from price_audit import timestamp
from point_in_time_data import timestamp as known_instant


# Cash from all operations and after-tax earnings attributable to the parent.
# Each tuple is (public-screen section, field, instant or duration, sign).
TAGS = {
    'us-gaap:NetCashProvidedByUsedInOperatingActivities': ('cashflow', 'OperatingCashFlow', 'duration', 1),
    'ifrs-full:CashFlowsFromUsedInOperatingActivities': ('cashflow', 'OperatingCashFlow', 'duration', 1),
    'us-gaap:PaymentsToAcquireProductiveAssets': ('cashflow', 'CapitalExpenditure', 'duration', -1),
    'us-gaap:OperatingIncomeLoss': ('income', 'OperatingIncome', 'duration', 1),
    'ifrs-full:ProfitLossFromOperatingActivities': ('income', 'OperatingIncome', 'duration', 1),
    'us-gaap:NetIncomeLoss': ('income', 'NetIncome', 'duration', 1),
    'ifrs-full:ProfitLossAttributableToOwnersOfParent': ('income', 'NetIncome', 'duration', 1),
    'us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic': ('income', 'NetIncomeCommonStockholders', 'duration', 1),
    'us-gaap:Assets': ('balance', 'TotalAssets', 'instant', 1),
    'ifrs-full:Assets': ('balance', 'TotalAssets', 'instant', 1),
    'us-gaap:CashAndCashEquivalentsAtCarryingValue': ('balance', 'CashAndCashEquivalents', 'instant', 1),
}
# The +1 immediate children of PaymentsToAcquireProductiveAssets in the FASB
# 2025/2026 cash flow calculation linkbase. Never combine parent and children.
CAPEX_PARTS = ('PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsForSoftware',
               'PaymentsToAcquireIntangibleAssets', 'PaymentForAcquisitionCryptoAsset',
               'PaymentsToAcquireMineralRights', 'PaymentsToAcquireEquipmentOnLease',
               'PaymentsForDelayedTaxExemptExchange', 'PaymentsToAcquireOtherProductiveAssets')
IFRS_PURCHASES = ('PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities',
                  'PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities',
                  'PurchaseOfOtherLongtermAssetsClassifiedAsInvestingActivities',
                  'PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets')
# Balance totals need a same-filing scope check. In particular vendor treatment
# of operating leases varies, and preferred stock's par value is not its claim.
BALANCE_PROOFS = {
    'TotalDebt': ('DebtAndCapitalLeaseObligations', 'OperatingLeaseLiability'),
    'CommonStockEquity': ('StockholdersEquity', 'PreferredStockSharesOutstanding'),
}
PERIOD_ANCHORS = ('us-gaap:Revenues', 'us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax',
                  'us-gaap:ProfitLoss', 'ifrs-full:Revenue', 'ifrs-full:ProfitLoss')
FORMS = {'10-K', '10-Q', '20-F', '40-F', '6-K'}
ACCESSION = re.compile(r'[0-9]{10}-[0-9]{2}-[0-9]{6}')


def _identity(value):
    text = str(value)
    if not re.fullmatch(r'[0-9]{1,10}', text) or int(text) == 0:
        raise ValueError('CIK_REQUIRED')
    return text.zfill(10)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


class BulkMembers:
    """Read named members without expanding either nightly archive."""

    def __init__(self, archive):
        self.archive = archive
        self.count = Counter(archive.namelist())

    def read(self, name):
        if self.count[name] != 1:
            raise ValueError('MISSING_OR_AMBIGUOUS_BULK_MEMBER:' + name)
        info = self.archive.getinfo(name)
        if info.file_size > 64 * 1024 * 1024:
            raise ValueError('SEC_MEMBER_EXCEEDS_64_MIB')
        raw = self.archive.read(info)
        return json.loads(raw), hashlib.sha256(raw).hexdigest()


def _window(information_cutoff, period_ends):
    cutoff = timestamp(information_cutoff)
    ends = None if period_ends is None else {date.fromisoformat(d) for d in period_ends}
    earliest = min(ends) if ends else cutoff.date() - timedelta(days=760)
    return cutoff, ends, earliest


class BulkStatements:
    """Reuse indexed, bounded SEC ZIP readers over a batch of mapped CIKs."""

    def __init__(self, companyfacts_zip, submissions_zip):
        self.paths = (companyfacts_zip, submissions_zip)
        self.stack = ExitStack()

    def __enter__(self):
        try:
            self.facts, self.submissions = [BulkMembers(self.stack.enter_context(ZipFile(p))) for p in self.paths]
            return self
        except BaseException:
            self.stack.close()
            raise

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)

    def read(self, cik, information_cutoff, *, period_ends=None, require_observed=False, capture_receipt=None):
        cik = _identity(cik)
        try:
            return self._read(cik, information_cutoff, period_ends, require_observed, capture_receipt)
        except (KeyError, TypeError, AttributeError, IndexError) as exc:
            raise ValueError('MALFORMED_SEC_ISSUER_MEMBER:' + cik) from exc

    def _read(self, cik, information_cutoff, period_ends, require_observed, capture_receipt):
        name = 'CIK' + cik + '.json'
        payload, facts_hash = self.facts.read(name)
        index, submissions_hash = self.submissions.read(name)
        cutoff, _, earliest = _window(information_cutoff, period_ends)
        historical, hashes = {}, {}
        for item in index['filings'].get('files', []):
            if item['filingFrom'] > cutoff.date().isoformat() or item['filingTo'] < (earliest - timedelta(days=380)).isoformat():
                continue
            filename = item['name']
            if not re.fullmatch(r'CIK' + cik + r'-submissions-[0-9]+\.json', filename):
                raise ValueError('UNEXPECTED_HISTORICAL_SUBMISSIONS_MEMBER')
            historical[filename], hashes[filename] = self.submissions.read(filename)
        result = statement_facts(payload, index, cik, information_cutoff, period_ends=period_ends,
                                 older_submissions=historical, require_observed=require_observed,
                                 capture_receipt=capture_receipt)
        result['source_members'] = {'companyfacts': {name: facts_hash},
                                    'submissions': {name: submissions_hash, **hashes}}
        return result


def _filing_index(submissions, older, cik):
    names = {entry['name'] for entry in submissions['filings'].get('files', [])}
    for name in older:
        if name not in names or not re.fullmatch(r'CIK' + cik + r'-submissions-[0-9]+\.json', name):
            raise ValueError('UNBOUND_HISTORICAL_SUBMISSIONS_MEMBER')
    keys = ('accessionNumber', 'form', 'filingDate')
    result = {}
    for columns in (submissions['filings']['recent'], *older.values()):
        arrays = [columns.get(key) for key in keys]
        if not all(isinstance(a, list) for a in arrays):
            raise ValueError('MISALIGNED_SEC_SUBMISSIONS_COLUMNS')
        for key in ('acceptanceDateTime', 'reportDate'):
            arrays.append(columns.get(key, [None] * len(arrays[0])))
        if not all(isinstance(a, list) and len(a) == len(arrays[0]) for a in arrays):
            raise ValueError('MISALIGNED_SEC_SUBMISSIONS_COLUMNS')
        for acc, form, filed, accepted, report_end in zip(*arrays):
            if form.removesuffix('/A') not in FORMS:
                continue
            record = (form, filed, accepted, report_end)
            if acc in result and result[acc] != record:
                raise ValueError('CONFLICTING_SEC_SUBMISSIONS_ACCESSION:' + str(acc))
            result[acc] = record
    return result


def _quarter_count(days):
    for count, (lo, hi) in enumerate(((70, 105), (155, 205), (240, 295), (350, 380)), 1):
        if lo <= days <= hi:
            return count
    return None


def _collect(payload, filings, cutoff, earliest, issue):
    observations = defaultdict(list)
    calendar = {}
    for acc, (form, filed, accepted, report_end) in filings.items():
        # A 6-K's cover date may describe an event; require statement facts.
        if form.removesuffix('/A') == '6-K' or not report_end or not accepted or timestamp(accepted) > cutoff:
            continue
        if not isinstance(acc, str) or not ACCESSION.fullmatch(acc):
            raise ValueError('INVALID_SUBMISSIONS_ACCESSION')
        end = date.fromisoformat(report_end)
        if earliest <= end <= min(date.fromisoformat(filed), cutoff.date()):
            calendar.setdefault(end, {'accession': acc, 'form': form, 'accepted_at': accepted,
                                      'source': 'submissions.reportDate'})
    balance_legs = {'us-gaap:' + tag for pair in BALANCE_PROOFS.values() for tag in pair}
    for concept in (*TAGS, *PERIOD_ANCHORS, *sorted(balance_legs), *('us-gaap:' + part for part in CAPEX_PARTS),
                    *('ifrs-full:' + part for part in IFRS_PURCHASES)):
        namespace, tag = concept.split(':')
        units = payload.get('facts', {}).get(namespace, {}).get(tag, {}).get('units', {})
        other_currency = {(r.get('accn'), r.get('start'), r.get('end')) for unit, rows in units.items()
                          if unit != 'USD' and re.fullmatch('[A-Z]{3}', unit) for r in rows}
        kind = TAGS[concept][2] if concept in TAGS else ('instant' if concept in balance_legs else 'duration')
        required_unit = 'shares' if tag == 'PreferredStockSharesOutstanding' else 'USD'
        candidates = ((unit, pos, row) for unit, rows in units.items()
                      if unit == required_unit or (kind == 'duration' and re.fullmatch('[A-Z]{3}', unit))
                      for pos, row in enumerate(rows))
        for unit, pos, row in candidates:
            end = date.fromisoformat(row['end'])
            if not earliest - timedelta(days=380) <= end <= cutoff.date():
                continue
            acc = row.get('accn')
            form = row.get('form', '')
            if form.removesuffix('/A') not in FORMS:
                continue
            if not isinstance(acc, str) or not ACCESSION.fullmatch(acc):
                raise ValueError('INVALID_COMPANYFACTS_ACCESSION')
            filed = date.fromisoformat(row['filed'])
            if filed > cutoff.date() or end > filed:
                continue
            filing = filings.get(acc)
            if not filing or not filing[2]:
                issue(concept, end, 'FILING_ACCEPTANCE_UNAVAILABLE')
                continue
            if (form, row['filed']) != filing[:2]:
                raise ValueError('COMPANYFACTS_SUBMISSIONS_MISMATCH:' + acc)
            if timestamp(filing[2]) > cutoff:
                continue
            if any(k in row for k in ('dimensions', 'segment', 'scenario')):
                if unit == required_unit:
                    issue(concept, end, 'ENTITY_SCOPE_UNRESOLVED')
                continue
            start = date.fromisoformat(row['start']) if row.get('start') else None
            if (kind == 'instant') != (start is None) or (start and _quarter_count((end - start).days + 1) is None):
                continue
            if type(row.get('val')) not in (int, float) or not Decimal(str(row['val'])).is_finite():
                raise ValueError('NONNUMERIC_SEC_FACT:' + concept)
            pointer = f'/facts/{namespace}/{tag}/units/{unit}/{pos}'
            if kind == 'duration' and end >= earliest and end not in calendar:
                calendar[end] = {'accession': acc, 'form': form, 'accepted_at': filing[2],
                                 'source': pointer, 'fact_sha256': _digest(row)}
            if unit != required_unit or concept in PERIOD_ANCHORS:
                continue
            if required_unit == 'USD' and (acc, row.get('start'), row['end']) in other_currency:
                issue(concept, end, 'MULTIPLE_REPORTED_CURRENCIES')
                continue
            source = {'concept': concept, 'unit': unit, 'accession': acc, 'form': form, 'filed': row['filed'],
                      'accepted_at': filing[2], 'period_start': row.get('start'), 'period_end': row['end'],
                      'reported_value': str(row['val']), 'fact_sha256': _digest(row),
                      'source_pointer': pointer}
            observations[concept].append((start, end, Decimal(str(row['val'])), source))
    return observations, calendar


def _balance_totals(observations, field, issue):
    amount_tag, scope_tag = BALANCE_PROOFS[field]
    dates = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for tag in (amount_tag, scope_tag):
        for _, end, value, source in observations.get('us-gaap:' + tag, ()):
            dates[end][source['accession']][tag].append((value, source))
    selected = []
    for end, by_accession in dates.items():
        amounts = {v for legs in by_accession.values() for v, _ in legs[amount_tag]}
        scopes = {v for legs in by_accession.values() for v, _ in legs[scope_tag]}
        if len(amounts) != 1 or scopes != {0} or (field == 'TotalDebt' and min(amounts) < 0):
            issue(field, end, 'BALANCE_SCOPE_OR_REPORTED_VALUE_UNRESOLVED')
            continue
        if not any(legs[amount_tag] and legs[scope_tag] for legs in by_accession.values()):
            issue(field, end, 'BALANCE_SCOPE_NOT_IN_SAME_FILING')
            continue
        for acc, legs in by_accession.items():
            if not legs[amount_tag] or not legs[scope_tag]:
                continue
            proof = {'accession': acc, 'method': 'REPORTED_TOTAL_WITH_EXPLICIT_ZERO_SCOPE',
                     'components': [src for rows in legs.values() for _, src in rows],
                     'period_start': None, 'period_end': end.isoformat()}
            selected.append((None, end, next(iter(amounts)), proof))
    return selected


def _capex_components(observations, issue):
    """Build the total only when every distinct contributor is explicit in one filing."""
    groups = defaultdict(lambda: defaultdict(list))
    for part in CAPEX_PARTS:
        for start, end, value, source in observations.get('us-gaap:' + part, ()):
            groups[start, end, source['accession']][part].append((value, source))
    concept = 'us-gaap:PaymentsToAcquireProductiveAssets'
    totals = {(start, end, src['accession']) for start, end, _, src in observations.get(concept, ())}
    for (start, end, acc), parts in groups.items():
        if parts.keys() != set(CAPEX_PARTS):
            if (start, end, acc) not in totals:
                issue('CapitalExpenditure', end, 'INCOMPLETE_GROSS_CAPEX_COMPONENTS')
            continue
        values, sources = [], []
        for name in CAPEX_PARTS:
            candidates = {v for v, _ in parts[name]}
            if len(candidates) != 1 or min(candidates) < 0:
                raise ValueError('CONFLICTING_OR_NEGATIVE_GROSS_CAPEX_COMPONENT:' + name)
            values.append(candidates.pop())
            sources.extend(source for _, source in parts[name])
        return_source = {'accession': acc, 'concept': concept, 'method': 'SUM_COMPLETE_REPORTED_COMPONENTS',
                         'components': sources, 'period_start': start.isoformat(), 'period_end': end.isoformat()}
        observations[concept].append((start, end, sum(values), return_source))


def _ifrs_capex(observations, issue):
    # The IAS 7 aggregate can include investment property or other noncurrent
    # assets whose basis is unknown. Admit only the reconciled productive part.
    groups = defaultdict(lambda: defaultdict(list))
    for tag in IFRS_PURCHASES:
        for start, end, value, source in observations.get('ifrs-full:' + tag, ()):
            groups[start, end, source['accession']][tag].append((value, source))
    result, unresolved = [], set()
    ppe, intangible, other, total = IFRS_PURCHASES
    for (start, end, acc), parts in groups.items():
        amounts = {tag: {value for value, _ in rows} for tag, rows in parts.items()}
        if any(len(values) != 1 or min(values) < 0 for values in amounts.values()):
            raise ValueError('CONFLICTING_OR_NEGATIVE_IFRS_CAPEX_COMPONENT:' + acc)
        numbers = {tag: next(iter(values)) for tag, values in amounts.items()}
        if ppe not in numbers or intangible not in numbers or not ({total, other} & numbers.keys()):
            issue('CapitalExpenditure', end, 'INCOMPLETE_GROSS_CAPEX_COMPONENTS')
            continue
        value = numbers[ppe] + numbers[intangible]
        if (other in numbers and numbers[other] != 0) or (total in numbers and numbers[total] != value):
            issue('CapitalExpenditure', end, 'OTHER_NONCURRENT_ASSET_PURCHASE_SCOPE_UNRESOLVED')
            unresolved.add((start, end))
            continue
        source = {'accession': acc, 'method': 'RECONCILED_IFRS_GROSS_PURCHASES',
                  'components': [source for rows in parts.values() for _, source in rows],
                  'period_start': start.isoformat(), 'period_end': end.isoformat()}
        result.append((start, end, value, source))
    return [row for row in result if row[:2] not in unresolved]


def _series(rows, spec, ends, earliest, issue):
    section, field, kind, sign = spec
    periods = defaultdict(list)
    for start, end, value, source in rows:
        periods[start, end].append((value, source))
    by_end = defaultdict(list)
    for (start, end), records in sorted(periods.items()):
        if end < earliest or (ends is not None and end not in ends):
            continue
        paths = by_end[end]
        if kind == 'instant' or _quarter_count((end - start).days + 1) == 1:
            paths.append((start, records, [], 'REPORTED'))
            continue
        count = _quarter_count((end - start).days + 1)
        for (prior_start, prior_end), previous in periods.items():
            if prior_start == start and _quarter_count((prior_end - start).days + 1) == count - 1 and _quarter_count((end - prior_end).days) == 1:
                paths.append((prior_end + timedelta(days=1), records, previous, 'YTD_DIFFERENCE'))
    resolved = {}
    for end, paths in by_end.items():
        values, proofs = set(), []
        invalid = False
        for first, current, previous, method in paths:
            a, b = {v for v, _ in current}, {v for v, _ in previous}
            if len(a) != 1 or len(b) > 1 or (sign < 0 and min(a | b) < 0):
                invalid = True
                break
            value = (next(iter(a)) - (next(iter(b)) if b else 0)) * sign
            if field == 'CapitalExpenditure' and value > 0:
                invalid = True
                break
            values.add((first, value))
            proofs.append({'method': method, 'current': [s for _, s in current],
                           'minus': [s for _, s in previous]})
        if invalid or len(values) > 1:
            issue(field, end, 'CONFLICTING_VALUES_PERIODS_OR_SIGN')
        elif values:
            first, value = values.pop()
            resolved[end.isoformat()] = {'value': str(value) if value else '0', 'unit': 'USD',
                'period_start': first.isoformat() if first else None, 'period_end': end.isoformat(),
                'method': proofs[0]['method'] if len(proofs) == 1 else 'RECONCILED_PATHS', 'sources': proofs}
        else:
            issue(field, end, 'MATCHING_PRIOR_YTD_REQUIRED')
    return resolved


def observed_input_hashes(companyfacts, submissions, older_submissions=None):
    """Canonical JSON content hashes for a capture receipt, independent of ZIP serialization."""
    return {'companyfacts': _digest(companyfacts), 'submissions': _digest(submissions),
            'older_submissions': {name: _digest(value) for name, value in (older_submissions or {}).items()}}


def _availability(companyfacts, submissions, older, information_cutoff, require_observed, receipt):
    if type(require_observed) is not bool:
        raise ValueError('BOOLEAN_REQUIRE_OBSERVED_REQUIRED')
    if not require_observed:
        if receipt is not None:
            raise ValueError('CAPTURE_RECEIPT_REQUIRES_OBSERVED_MODE')
        return {'basis': 'SEC_ACCEPTANCE_PROXY', 'bound_to_declared_capture_by_cutoff': False,
                'scope': 'Acceptance cutoff on supplied archives. Public dissemination and archive vintage are unestablished.'}
    if not isinstance(receipt, dict) or set(receipt) != {'source_ref', 'observed_at', 'input_hashes'}:
        raise ValueError('CAPTURE_RECEIPT_REQUIRED')
    if not isinstance(receipt['source_ref'], str) or not receipt['source_ref'].strip():
        raise ValueError('CAPTURE_SOURCE_REFERENCE_REQUIRED')
    if not isinstance(receipt['observed_at'], str):
        raise ValueError('CAPTURE_TIMESTAMP_REQUIRED')
    observed = timestamp(known_instant(receipt['observed_at']))
    if observed > timestamp(known_instant(information_cutoff)):
        raise ValueError('CAPTURE_AFTER_INFORMATION_CUTOFF')
    if receipt['input_hashes'] != observed_input_hashes(companyfacts, submissions, older):
        raise ValueError('CAPTURE_INPUT_HASH_MISMATCH')
    # A real capture cannot already contain a submission accepted later.
    for columns in (submissions['filings']['recent'], *older.values()):
        if any(value and timestamp(known_instant(value)) > observed for value in columns.get('acceptanceDateTime', [])):
            raise ValueError('SUBMISSION_ACCEPTED_AFTER_DECLARED_CAPTURE')
    return {'basis': 'SOURCE_OBSERVATION', 'bound_to_declared_capture_by_cutoff': True,
            'source_ref': receipt['source_ref'], 'observed_at': receipt['observed_at'],
            'input_hashes': receipt['input_hashes'],
            'scope': 'Content matches the declared capture by cutoff. The observer, clock, earliest dissemination and completeness are not authenticated.'}


def statement_facts(companyfacts, submissions, cik, information_cutoff, *, period_ends=None, older_submissions=None,
                    require_observed=False, capture_receipt=None):
    """Produce accession-bound USD field candidates. Multi-period totals are never individual quarters."""
    cik = _identity(cik)
    if not isinstance(companyfacts, dict) or not isinstance(companyfacts.get('facts'), dict) or 'cik' not in companyfacts:
        raise ValueError('MISSING_COMPANYFACTS_IDENTITY_OR_FACTS:' + cik)
    if not isinstance(submissions, dict) or 'cik' not in submissions or not isinstance(submissions.get('filings'), dict):
        raise ValueError('MISSING_SUBMISSIONS_IDENTITY_OR_FILINGS:' + cik)
    if _identity(companyfacts['cik']) != cik or _identity(submissions['cik']) != cik:
        raise ValueError('SEC_ISSUER_CIK_MISMATCH')
    cutoff, ends, earliest = _window(information_cutoff, period_ends)
    issues = set()
    def issue(field, end, reason):
        issues.add((field, end.isoformat(), reason))
    index = _filing_index(submissions, older_submissions or {}, cik)
    availability = _availability(companyfacts, submissions, older_submissions or {}, information_cutoff,
                                 require_observed, capture_receipt)
    observed, calendar = _collect(companyfacts, index, cutoff, earliest, issue)
    _capex_components(observed, issue)
    fields = {'cashflow': {}, 'income': {}, 'balance': {}}
    frameworks = set()
    series = [(concept, spec, observed[concept]) for concept, spec in TAGS.items() if concept in observed]
    for field in BALANCE_PROOFS:
        series.append(('us-gaap:' + field, ('balance', field, 'instant', 1),
                       _balance_totals(observed, field, issue)))
    series.append(('ifrs-full:reconciled_gross_purchases', ('cashflow', 'CapitalExpenditure', 'duration', -1),
                   _ifrs_capex(observed, issue)))
    for concept, spec, rows in series:
        section, field, _, _ = spec
        selected = _series(rows, spec, ends, earliest, issue)
        if selected:
            frameworks.add(concept.split(':')[0])
            fields[section][field] = selected
    if len(frameworks) > 1:
        raise ValueError('MULTIPLE_ACCOUNTING_FRAMEWORKS_REQUIRE_REVIEW')
    period_sources = {end.isoformat(): proof for end, proof in sorted(calendar.items())
                      if ends is None or end in ends}
    return {'cik': cik, 'information_cutoff': information_cutoff, 'fields': fields, 'availability': availability,
            'statement_period_ends': list(period_sources), 'statement_period_sources': period_sources,
            'issues': [{'field': field, 'period_end': end, 'reason': why} for field, end, why in sorted(issues)]}


def main():
    import argparse
    from pathlib import Path
    from zipfile import BadZipFile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('companyfacts_zip', type=Path)
    parser.add_argument('submissions_zip', type=Path)
    parser.add_argument('cik')
    parser.add_argument('information_cutoff')
    parser.add_argument('--period-end', action='append', dest='period_ends')
    parser.add_argument('--capture-receipt', type=Path, help='Require inputs observed by cutoff; supply the retained capture receipt')
    args = parser.parse_args()
    try:
        receipt = None
        if args.capture_receipt is not None:
            if args.capture_receipt.stat().st_size > 1024 * 1024:
                raise ValueError('CAPTURE_RECEIPT_SIZE_LIMIT')
            receipt = json.loads(args.capture_receipt.read_text(encoding='utf-8-sig'))
        with BulkStatements(args.companyfacts_zip, args.submissions_zip) as archives:
            result = archives.read(args.cik, args.information_cutoff, period_ends=args.period_ends,
                                   require_observed=args.capture_receipt is not None, capture_receipt=receipt)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, BadZipFile) as exc:
        parser.exit(2, f'edgar_statement_facts: {exc}\n')


if __name__ == '__main__':
    main()
