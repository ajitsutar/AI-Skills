import hashlib
import json
from decimal import Decimal
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from planning_alignment import portfolio_reconciliation


def observation():
    return {'currency':'USD','baseline_rebalance':{
                'equity':'400','cash':'65','holdings':{'CLASS1':'2','FUND':'1'},
                'prices':{'CLASS1':'60','FUND':'150'},'targets':{'CLASS1':'0.4','FUND':'0.25'},
                'max_turnover':'0.075'},
            'identities':{'CLASS1':{'issuer_id':'COMPANY','kind':'common_stock'},
                          'CLASS2':{'issuer_id':'COMPANY','kind':'common_stock'},
                          'FUND':{'issuer_id':'FUND_MANAGER','kind':'ETF'}},
            'funds':[{'symbol':'FUND','holdings_as_of':'2029-03-01','holdings_coverage':'0.3',
                      'holdings':[{'symbol':'CLASS2','weight':'0.3'}]}]}


def reconcile(source):
    text=json.dumps(source)
    return portfolio_reconciliation({'source_utf8':text,'source_sha256':hashlib.sha256(text.encode()).hexdigest(),
                                     'currency':source['currency'],'role':'supplied_observation'})


class SourceValuationTests(unittest.TestCase):
    def test_inclusive_basis_controls_each_output_and_fund_unknown_stays_separate(self):
        row = reconcile(observation())
        self.assertEqual(Decimal(row['total_account_equity']), 400)
        self.assertEqual(Decimal(row['priced_holdings_total']), 270)
        self.assertEqual(Decimal(row['unexplained_equity_difference']), 65)
        self.assertEqual(Decimal(row['current_weights']['FUND']), Decimal('0.375'))
        self.assertEqual(Decimal(row['target_rows']['CLASS1']['gap']), 40)
        self.assertEqual(Decimal(row['target_rows']['FUND']['gap']), -50)
        self.assertEqual(Decimal(row['turnover_amount']), 30)
        issuer = row['issuer_exposure']['groups']['COMPANY']
        self.assertEqual(Decimal(issuer['notional']), 165)
        self.assertEqual(Decimal(issuer['fraction_of_denominator']), Decimal('0.4125'))
        self.assertEqual(Decimal(row['issuer_exposure']['unknown_notional']), 105)

    def test_explicit_securities_only_and_consistent_redundant_values(self):
        for form in ('named_securities_value','qualified_equity','both_values'):
            source = observation()
            account = source['baseline_rebalance']
            if form == 'qualified_equity':
                account.update(equity_basis='securities_only',equity='335')
            else:
                account['securities_only_value']='335'
                if form == 'named_securities_value':
                    del account['equity']
            with self.subTest(form=form):
                row = reconcile(source)
                self.assertEqual(Decimal(row['total_account_equity']), 400)
                self.assertEqual(Decimal(row['turnover_amount']), 30)

    def test_conflicting_or_unknown_declarations_and_unpriced_holdings(self):
        for field, value, error in [('equity_basis','unspecified','UNKNOWN_ACCOUNT_EQUITY_BASIS'),
                                    ('securities_only_value','400','CONFLICTING_ACCOUNT_VALUATIONS'),
                                    ('prices',{'FUND':150},'MISSING_POSITION_MARK')]:
            source = observation()
            source['baseline_rebalance'][field]=value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,error):
                reconcile(source)
        source=observation()
        del source['baseline_rebalance']['equity']
        with self.assertRaisesRegex(ValueError,'DECLARED_ACCOUNT_OR_SECURITIES_ONLY_VALUE_REQUIRED'):
            reconcile(source)

    def test_signed_component_excess_and_absent_policy_are_retained(self):
        source=observation()
        account=source['baseline_rebalance']
        account.update(equity='325')
        del account['max_turnover'], account['targets']
        row=reconcile(source)
        self.assertEqual(Decimal(row['unexplained_equity_difference']),-10)
        self.assertIsNone(row['turnover_amount'])
        self.assertEqual(row['target_rows'],{})

    def test_changed_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'ACCOUNT_SOURCE_HASH_MISMATCH'):
            portfolio_reconciliation({'source_utf8':'{}','source_sha256':'0'*64})


if __name__=='__main__':
    unittest.main()
