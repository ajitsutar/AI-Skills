from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from trade_sample_claims import evaluate


class TradeSampleClaimsTests(unittest.TestCase):
    def test_frequent_wins_with_negative_profit(self):
        rows=[dict(id=str(i),gross_pnl=v,fees=0.5,slippage=0.25) for i,v in enumerate([1,1,-3])]
        out=evaluate(dict(currency='USD',trades=rows),'supplied_observation')
        self.assertTrue(out['net']['majority_positive'])
        self.assertFalse(out['net']['sample_profitable'])
        self.assertEqual(out['net']['denominator'],3)
        self.assertIsNone(out['scalability'])

    def test_empty_sample_and_mixed_bases(self):
        self.assertIsNone(evaluate({'trades':[]},'supplied_observation')['net'])
        with self.assertRaises(ValueError):
            evaluate({'trades':[{'net_pnl':1},{'gross_pnl':2}]},'supplied_observation')


if __name__ == '__main__':
    unittest.main()
