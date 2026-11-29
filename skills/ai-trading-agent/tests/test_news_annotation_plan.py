import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from annotation_kit import testing_plan


class NewsAnnotationPlanTests(unittest.TestCase):
    def test_blinded_plan_and_outcomes_remain_unpopulated(self):
        plan = testing_plan([{'id':'source-one','prediction':'confidential prediction','outcome':18431}])
        self.assertNotIn('confidential prediction',json.dumps(plan))
        self.assertNotIn('18431',json.dumps(plan))
        self.assertEqual(plan['scored_units'],0)
        self.assertNotEqual(id(plan['reviewer_a'][0]),id(plan['reviewer_b'][0]))
        self.assertIsNone(plan['adjudication'][0]['final_label'])
        self.assertTrue({'comparison','confounding','timing','net_outcomes'} <= set(plan['event_study']))


if __name__ == '__main__':
    unittest.main()
