import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fill_snapshot import describe

class Snapshot(unittest.TestCase):
    def test_direction_fee_currency_and_posting_have_separate_bases(self):
        base=dict(requested_quantity=5,cumulative_filled=2,average_price=8,fee='0.2',currency='EUR',fee_currency='EUR')
        self.assertEqual(describe(base)['remaining_quantity'],'3')
        self.assertIsNone(describe(base)['implied_cash_delta'])
        self.assertEqual(describe(dict(base,side='sell'))['implied_cash_delta'],'15.8')
        self.assertEqual(describe(dict(base,side='buy'))['implied_cash_delta'],'-16.2')
        self.assertIsNone(describe(dict(base,side='sell',fee_currency='USD'))['implied_cash_delta'])
        self.assertFalse(describe(dict(base,side='sell'))['observed_cash_posting'])
        with self.assertRaises(ValueError):
            describe(dict(base,cumulative_filled=8))

if __name__=='__main__':
    unittest.main()
