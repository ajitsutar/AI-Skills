"""Quarter- and accession-level regressions for the free EDGAR fallback."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from edgar_statement_facts import BulkStatements, CAPEX_PARTS, IFRS_PURCHASES, observed_input_hashes, statement_facts


CIK = '0000000042'
CUTOFF = '2026-11-04T20:00:00+00:00'
OCF = 'NetCashProvidedByUsedInOperatingActivities'
CAPEX = 'PaymentsToAcquireProductiveAssets'


class StatementFixture:
    def __init__(self):
        self.payload = {'cik': 42, 'facts': {}}
        self.recent = {key: [] for key in ('form', 'filingDate', 'accessionNumber', 'acceptanceDateTime')}
        self.subs = {'cik': CIK, 'filings': {'recent': self.recent, 'files': []}}

    def filing(self, accepted, form='10-Q'):
        acc = '0000000042-26-' + str(len(self.recent['form']) + 1).zfill(6)
        for key, value in [('form', form), ('filingDate', accepted[:10]),
                           ('accessionNumber', acc), ('acceptanceDateTime', accepted)]:
            self.recent[key].append(value)
        return acc

    def fact(self, acc, tag, start, end, value, *, unit='USD', namespace='us-gaap', **extra):
        i = self.recent['accessionNumber'].index(acc)
        units = self.payload['facts'].setdefault(namespace, {}).setdefault(tag, {'units': {}})['units']
        row = {'end': end, 'val': value, 'filed': self.recent['filingDate'][i], 'accn': acc,
               'form': self.recent['form'][i], **extra}
        if start is not None:
            row['start'] = start
        units.setdefault(unit, []).append(row)
        return row

    def check(self, **kwargs):
        return statement_facts(self.payload, self.subs, CIK, CUTOFF, **kwargs)


class StatementFactsTests(unittest.TestCase):
    def setUp(self):
        self.f = StatementFixture()
        self.q1 = self.f.filing('2026-05-01T15:30:00Z')
        self.q2 = self.f.filing('2026-08-20T14:30:00Z', '6-K')
        self.q3 = self.f.filing('2026-11-04T19:59:59Z')

    def test_same_minute_acceptance_requires_separate_capture_for_strict_replay(self):
        self.f.fact(self.q3, 'Assets', None, '2026-09-30', 300)
        proxy = self.f.check()
        self.assertEqual(proxy['availability']['basis'], 'SEC_ACCEPTANCE_PROXY')
        self.assertFalse(proxy['availability']['bound_to_declared_capture_by_cutoff'])
        content = observed_input_hashes(self.f.payload, self.f.subs)
        receipt = {'observed_at': CUTOFF, 'source_ref': 'fictional retained collector run 1', 'input_hashes': content}
        result = self.f.check(require_observed=True, capture_receipt=receipt)
        self.assertEqual(result['fields'], proxy['fields'])
        self.assertEqual(result['availability']['observed_at'], CUTOFF)
        self.assertTrue(result['availability']['bound_to_declared_capture_by_cutoff'])
        cases = [(None, 'CAPTURE_RECEIPT_REQUIRED'),
                 ({**receipt, 'observed_at': '2026-11-04T20:00:01Z'}, 'CAPTURE_AFTER_INFORMATION_CUTOFF'),
                 ({**receipt, 'observed_at': '2026-11-04T19:59:58Z'}, 'ACCEPTED_AFTER_DECLARED_CAPTURE'),
                 ({**receipt, 'observed_at': '2026-11-04'}, 'offset-aware'),
                 ({**receipt, 'observed_at': '2026-11-04T20:00:00-00:00'}, 'offset must be known'),
                 ({**receipt, 'observed_at': '2026-11-04T20:00:00.0000009Z'}, 'fractional digits'),
                 ({**receipt, 'source_ref': ''}, 'SOURCE_REFERENCE_REQUIRED')]
        for evidence, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                self.f.check(require_observed=True, capture_receipt=evidence)
        with self.assertRaisesRegex(ValueError, 'REQUIRES_OBSERVED_MODE'):
            self.f.check(capture_receipt=receipt)
        self.f.fact(self.q3, 'Assets', None, '2026-09-30', 450)
        with self.assertRaisesRegex(ValueError, 'CAPTURE_INPUT_HASH_MISMATCH'):
            self.f.check(require_observed=True, capture_receipt=receipt)

    def test_cli_requires_hashes_for_the_retained_historical_submissions(self):
        self.f.fact(self.q2, OCF, '2026-04-01', '2026-06-30', 123)
        old_name = 'CIK' + CIK + '-submissions-001.json'
        old = {key: [values.pop(1)] for key, values in self.f.recent.items()}
        self.f.subs['filings']['files'] = [{'name': old_name, 'filingFrom': '2026-08-20', 'filingTo': '2026-08-20'}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            name = 'CIK' + CIK + '.json'
            with ZipFile(root / 'facts.zip', 'w') as facts:
                facts.writestr(name, json.dumps(self.f.payload))
            with ZipFile(root / 'submissions.zip', 'w') as submissions:
                submissions.writestr(name, json.dumps(self.f.subs))
                submissions.writestr(old_name, json.dumps(old))
            receipt = {'observed_at': CUTOFF, 'source_ref': 'fictional archive receipt',
                       'input_hashes': observed_input_hashes(self.f.payload, self.f.subs, {old_name: old})}
            receipt_file = root / 'receipt.json'
            command = [sys.executable, '-B', str(Path(__file__).resolve().parents[1] / 'scripts' / 'edgar_statement_facts.py'),
                       str(root / 'facts.zip'), str(root / 'submissions.zip'), CIK, CUTOFF,
                       '--capture-receipt', str(receipt_file)]
            receipt_file.write_text(json.dumps(receipt), encoding='utf-8')
            accepted = json.loads(subprocess.check_output(command, text=True))
            self.assertEqual(accepted['fields']['cashflow']['OperatingCashFlow']['2026-06-30']['value'], '123')
            self.assertEqual(accepted['availability']['basis'], 'SOURCE_OBSERVATION')
            del receipt['input_hashes']['older_submissions'][old_name]
            receipt_file.write_text(json.dumps(receipt), encoding='utf-8')
            refused = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(refused.returncode, 2)
            self.assertIn('CAPTURE_INPUT_HASH_MISMATCH', refused.stderr)
            self.assertEqual(refused.stdout, '')

    def test_quarter_derivation_receipts_and_negative_outflow(self):
        for acc, end, cfo, capex in ((self.q1, '2026-03-31', -2, 7), (self.q2, '2026-06-30', 4, 17),
                                     (self.q3, '2026-09-30', 14, 17)):
            self.f.fact(acc, OCF, '2026-01-01', end, cfo)
            self.f.fact(acc, CAPEX, '2026-01-01', end, capex)
        self.f.fact(self.q2, OCF, '2026-04-01', '2026-06-30', 6)
        self.f.fact(self.q3, 'Assets', None, '2026-09-30', 300)
        self.f.fact(self.q3, 'NetIncomeLoss', '2026-07-01', '2026-09-30', -3)
        result = self.f.check()
        flows = result['fields']['cashflow']
        self.assertEqual({p: c['value'] for p,c in flows['OperatingCashFlow'].items()},
                         {'2026-03-31':'-2', '2026-06-30':'6', '2026-09-30':'10'})
        self.assertEqual(flows['OperatingCashFlow']['2026-06-30']['method'], 'RECONCILED_PATHS')
        leg = flows['CapitalExpenditure']['2026-06-30']
        self.assertEqual((leg['value'], leg['period_start'], leg['method']), ('-10','2026-04-01','YTD_DIFFERENCE'))
        self.assertEqual(leg['sources'][0]['current'][0]['accepted_at'], '2026-08-20T14:30:00Z')
        self.assertEqual(leg['sources'][0]['minus'][0]['accession'], self.q1)
        self.assertEqual(flows['CapitalExpenditure']['2026-09-30']['value'], '0')
        self.assertEqual(result['fields']['income']['NetIncome']['2026-09-30']['value'], '-3')
        self.assertEqual(result['fields']['balance']['TotalAssets']['2026-09-30']['value'], '300')

    def test_fiscal_quarter_four_and_incompatible_ytd(self):
        q3 = self.f.filing('2025-10-22T12:00:00Z')
        year = self.f.filing('2026-04-22T12:00:00Z','20-F')
        self.f.fact(q3,OCF,'2025-01-01','2025-09-30',60)
        self.f.fact(year,OCF,'2025-01-01','2025-12-31',93)
        self.f.fact(self.q2,CAPEX,'2026-01-03','2026-06-30',50)
        self.f.fact(self.q1,CAPEX,'2026-01-01','2026-03-31',14)
        flows=self.f.check(period_ends=['2025-12-31','2026-06-30'])['fields']['cashflow']
        self.assertEqual(flows['OperatingCashFlow']['2025-12-31']['value'],'33')
        self.assertNotIn('CapitalExpenditure',flows)

    def test_revisions_direct_and_derived_disagreements_and_negative_sign(self):
        for a,s,e,n in [(self.q1,'2026-01-01','2026-03-31',8),(self.q2,'2026-01-01','2026-06-30',20),
                        (self.q2,'2026-04-01','2026-06-30',13)]:
            self.f.fact(a,OCF,s,e,n)
        amendment=self.f.filing('2026-07-20T17:00:00Z','10-Q/A')
        self.f.fact(amendment,OCF,'2026-01-01','2026-03-31',15)
        self.f.fact(self.q2,CAPEX,'2026-04-01','2026-06-30',-1)
        self.f.fact(self.q1,'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations',
                    '2026-01-01','2026-03-31',10)
        r=self.f.check()
        self.assertEqual(r['fields']['cashflow'],{})
        self.assertEqual({x['reason'] for x in r['issues']},{'CONFLICTING_VALUES_PERIODS_OR_SIGN'})

    def test_full_constituents_require_matching_accession_and_explicit_values(self):
        legs=[5,1,1,0,0,0,0,0]
        for p,v in zip(CAPEX_PARTS,legs):
            self.f.fact(self.q1,p,'2026-01-01','2026-03-31',v)
        self.f.fact(self.q2,CAPEX_PARTS[0],'2026-04-01','2026-06-30',7)
        r=self.f.check()
        capex=r['fields']['cashflow']['CapitalExpenditure']
        self.assertEqual(capex['2026-03-31']['value'],'-7')
        self.assertEqual(capex['2026-03-31']['sources'][0]['current'][0]['method'],'SUM_COMPLETE_REPORTED_COMPONENTS')
        self.assertNotIn('2026-06-30',capex)
        self.assertIn('INCOMPLETE_GROSS_CAPEX_COMPONENTS',{i['reason'] for i in r['issues']})
        self.f.fact(self.q1,CAPEX,'2026-01-01','2026-03-31',9)
        self.assertNotIn('CapitalExpenditure',self.f.check()['fields']['cashflow'])

    def test_ifrs_cash_purchases_require_complete_productive_scope(self):
        ppe, intangible, other, total = IFRS_PURCHASES
        for acc, start, end, facts in (
                (self.q1, '2026-01-01', '2026-03-31', {ppe: 5, intangible: 2, total: 7}),
                (self.q2, '2026-04-01', '2026-06-30', {ppe: 3, intangible: 1, other: 0}),
                (self.q3, '2026-07-01', '2026-09-30', {ppe: 5, intangible: 2, total: 8})):
            for tag, value in facts.items():
                self.f.fact(acc, tag, start, end, value, namespace='ifrs-full')
        facts = self.f.check()
        quarters = facts['fields']['cashflow']['CapitalExpenditure']
        self.assertEqual({end: row['value'] for end, row in quarters.items()},
                         {'2026-03-31': '-7', '2026-06-30': '-4'})
        self.assertIn('OTHER_NONCURRENT_ASSET_PURCHASE_SCOPE_UNRESOLVED', {i['reason'] for i in facts['issues']})

    def test_acceptance_cuts_out_late_filing_and_ambiguous_units_and_dimensions(self):
        late=self.f.filing('2026-11-04T20:00:01Z','10-Q/A')
        self.f.fact(late,OCF,'2026-07-01','2026-09-30',999)
        self.f.fact(self.q3,OCF,'2026-07-01','2026-09-30',22)
        self.f.fact(self.q3,'Assets',None,'2026-09-30',15,dimensions={'some':'member'})
        self.f.fact(self.q3,CAPEX,'2026-07-01','2026-09-30',9,unit='EUR')
        self.f.fact(self.q3,CAPEX,'2026-07-01','2026-09-30',10)
        self.f.fact(self.q3,'OperatingIncomeLoss','2026-07-01','2026-09-30',12,unit='EUR')
        r=self.f.check()
        self.assertEqual(r['fields']['cashflow']['OperatingCashFlow']['2026-09-30']['value'],'22')
        self.assertNotIn('CapitalExpenditure',r['fields']['cashflow'])
        self.assertEqual(r['fields']['balance'],{})
        self.assertEqual(r['fields']['income'],{})
        self.assertEqual({i['reason'] for i in r['issues']},{'ENTITY_SCOPE_UNRESOLVED','MULTIPLE_REPORTED_CURRENCIES'})

    def test_period_calendar_retains_unscored_ends_with_cutoff_eligible_statement_evidence(self):
        late = self.f.filing('2026-11-04T20:00:01Z', '10-K')
        self.f.recent['reportDate'] = ['2026-03-31', '2026-08-18', '', '2026-10-31']
        # The interim filing discloses half-year revenue in EUR; a calendar
        # witness neither supplies a USD value nor turns six months into three.
        self.f.fact(self.q2, 'Revenue', '2026-01-01', '2026-06-30', 86, namespace='ifrs-full', unit='EUR')
        self.f.fact(self.q3, OCF, '2026-01-01', '2026-09-30', 30)
        self.f.fact(self.q3, OCF, '2026-05-01', '2026-07-31', 20, dimensions={'product':'x'})
        self.f.fact(self.q3, 'Assets', None, '2026-08-31', 40)
        self.f.fact(self.q3, OCF, '2026-10-01', '2026-10-10', 1)
        self.f.fact(late, OCF, '2026-08-01', '2026-10-31', 3)
        result = self.f.check()
        self.assertEqual(result['statement_period_ends'], ['2026-03-31', '2026-06-30', '2026-09-30'])
        proofs = result['statement_period_sources']
        self.assertEqual(proofs['2026-03-31']['source'], 'submissions.reportDate')
        self.assertEqual(proofs['2026-06-30']['source'], '/facts/ifrs-full/Revenue/units/EUR/0')
        self.assertEqual(result['fields']['cashflow'], {})
        self.assertEqual(result['fields']['income'], {})
        self.assertEqual(self.f.check(period_ends=['2026-06-30'])['statement_period_ends'], ['2026-06-30'])

    def test_balance_aggregate_requires_contemporaneous_lease_and_preferred_share_evidence(self):
        end = '2026-03-31'
        for tag, value, unit in [('DebtAndCapitalLeaseObligations', 25, 'USD'),
                                 ('OperatingLeaseLiability', 0, 'USD'),
                                 ('StockholdersEquity', -3, 'USD'),
                                 ('PreferredStockSharesOutstanding', 0, 'shares')]:
            self.f.fact(self.q1, tag, None, end, value, unit=unit)
        balance = self.f.check()['fields']['balance']
        self.assertEqual(balance['TotalDebt'][end]['value'], '25')
        equity = balance['CommonStockEquity'][end]
        self.assertEqual(equity['value'], '-3')
        self.assertEqual({s['unit'] for s in equity['sources'][0]['current'][0]['components']}, {'USD','shares'})
        # Subsequent accepted conflicting evidence for the same date blocks the
        # old receipt even if the newer accession does not restate the total.
        self.f.fact(self.q2, 'OperatingLeaseLiability', None, end, 1)
        self.f.fact(self.q2, 'PreferredStockSharesOutstanding', None, end, 2, unit='shares')
        self.assertEqual(self.f.check()['fields']['balance'], {})

    def test_unproven_balance_totals_and_cross_filing_joins_remain_unavailable(self):
        end = '2026-03-31'
        self.f.fact(self.q1, 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest', None, end, 103)
        self.f.fact(self.q1, 'PreferredStockValue', None, end, 0)
        self.f.fact(self.q1, 'PreferredStockSharesOutstanding', None, end, 0, unit='USD')
        self.f.fact(self.q1, 'ShortTermBorrowings', None, end, 0)
        self.f.fact(self.q1, 'DebtAndCapitalLeaseObligations', None, end, 25)
        self.f.fact(self.q2, 'OperatingLeaseLiability', None, end, 0)
        self.assertEqual(self.f.check()['fields']['balance'], {})
        self.assertIn('BALANCE_SCOPE_NOT_IN_SAME_FILING', {i['reason'] for i in self.f.check()['issues']})

    def test_identity_metadata_older_archives_and_ifrs(self):
        self.f.fact(self.q2, 'CashFlowsFromUsedInOperatingActivities', '2026-04-01','2026-06-30',3,
                    namespace='ifrs-full')
        with self.assertRaisesRegex(ValueError,'CIK_MISMATCH'):
            statement_facts(self.f.payload,self.f.subs,'123',CUTOFF)
        with self.assertRaisesRegex(ValueError,'MISSING_COMPANYFACTS_IDENTITY_OR_FACTS'):
            statement_facts({},self.f.subs,CIK,CUTOFF)
        name='CIK'+CIK+'-submissions-001.json'
        history={key:[values.pop(1)] for key,values in self.f.recent.items()}
        self.f.subs['filings']['files']=[{'name':name,'filingFrom':'2026-08-20','filingTo':'2026-08-20'}]
        self.assertIn('FILING_ACCEPTANCE_UNAVAILABLE',{i['reason'] for i in self.f.check()['issues']})
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            facts_file, sub_file=root/'f.zip',root/'s.zip'
            with ZipFile(facts_file,'w') as z:
                z.writestr('CIK'+CIK+'.json',json.dumps(self.f.payload))
            with ZipFile(sub_file,'w') as z:
                z.writestr('CIK'+CIK+'.json',json.dumps(self.f.subs))
                z.writestr(name,json.dumps(history))
            with BulkStatements(facts_file,sub_file) as pair:
                r=pair.read(CIK,CUTOFF)
                self.assertEqual(r['fields']['cashflow']['OperatingCashFlow']['2026-06-30']['value'],'3')
                self.assertEqual(len(r['source_members']['submissions'][name]),64)
                with self.assertRaisesRegex(ValueError,'MISSING_OR_AMBIGUOUS'):
                    pair.read('2',CUTOFF)
        with self.assertRaisesRegex(ValueError,'UNBOUND_HISTORICAL'):
            self.f.check(older_submissions={'other.json':history})
        history['filingDate']=['2026-08-21']
        with self.assertRaisesRegex(ValueError,'METADATA|MISMATCH'):
            self.f.check(older_submissions={name:history})


if __name__=='__main__':
    unittest.main()
