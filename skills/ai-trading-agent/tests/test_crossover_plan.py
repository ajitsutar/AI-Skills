import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from crossover_plan import design

class CrossoverPlan(unittest.TestCase):
    def test_first_defined_spread_cannot_alone_be_a_crossover(self):
        ordinary=design(2,4,8)
        self.assertEqual(ordinary['first_possible_evaluation_signal_close'],5)
        self.assertEqual(ordinary['first_possible_evaluation_fill_open'],6)
        warm=design(2,4,8,warmup_bars=4,delay_bars=1)
        self.assertEqual(warm['first_possible_evaluation_signal_close'],1)
        self.assertEqual(warm['first_possible_evaluation_fill_open'],3)
        self.assertFalse(warm['performance_calculated'])
        self.assertIn('execution',warm['coverage_requirements'])
        with self.assertRaises(ValueError):
            design(5,4,8)

if __name__=='__main__':
    unittest.main()
