import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ranking_alignment import compare_rankings


def side(payload,pointer):
    text=json.dumps(payload)
    return dict(sources={'record':dict(text=text,sha256=hashlib.sha256(text.encode()).hexdigest())},
                bindings={'horizon':dict(source_id='record',pointer=pointer)})


class TimeRoleTests(unittest.TestCase):
    def compare(self,left,right):
        return compare_rankings(dict(schema_version=1,left=left,right=right,identity_field='symbol'))

    def test_cutoff_is_unknown_even_when_both_sources_match(self):
        for key in ('as_of','observed_at','information_cutoff'):
            s=side({key:'2033-03-01'},'/'+key)
            self.assertEqual(self.compare(s,s)['dimensions']['horizon']['status'],'UNKNOWN')
        clock=side({'metadata':{'as_of':'2033-03-01'}},'/metadata')
        self.assertIsNone(self.compare(clock,clock)['dimensions']['horizon']['left'])

    def test_forward_horizon_and_missing_boundaries(self):
        left=side({'exit_at':'2033-05-01'},'/exit_at')
        right=side({'exit_at':'2033-06-01'},'/exit_at')
        self.assertEqual(self.compare(left,left)['dimensions']['horizon']['status'],'SAME')
        self.assertEqual(self.compare(left,right)['dimensions']['horizon']['status'],'DIFFERENT')
        self.assertEqual(self.compare(left,side({},'/exit_at'))['dimensions']['horizon']['status'],'UNKNOWN')
        full=side({'mandate':{'as_of':'2033-03-01','comparison_at':'2033-08-01'}},'/mandate')
        self.assertEqual(self.compare(full,full)['dimensions']['horizon']['status'],'SAME')


if __name__=='__main__':
    unittest.main()
