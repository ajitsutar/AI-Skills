import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from execution_handoff import handoff


class SubmissionCapabilities(unittest.TestCase):
    def test_connected_accounts_with_different_product_permissions(self):
        common = {'host_order_operation': {'status':'SUPPORTED','basis':'adapter advertises the operation'},
                  'task_order_authority': {'status':'SUPPORTED','basis':'approved simulated request'}}
        for permission in ('SUPPORTED', 'UNSUPPORTED'):
            facts = dict(common,account_instrument_order_entitlement={'status':permission,'basis':'product entitlement'})
            out = handoff({'amount':'20'},submission_evidence=facts)
            self.assertEqual(out['submission_capabilities']['account_instrument_order_entitlement']['status'],permission)
            self.assertEqual(out['payload'],{'amount':'20'})
            self.assertFalse(out['skill_submitted_order'])
        self.assertEqual(handoff(submission_evidence=common)['submission_capabilities']
                         ['account_instrument_order_entitlement']['status'],'UNKNOWN')
        self.assertNotIn('submission_capabilities',handoff({}))

if __name__=='__main__':
    unittest.main()
