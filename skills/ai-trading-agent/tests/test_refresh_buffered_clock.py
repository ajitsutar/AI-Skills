import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from refresh_exit_clock import buffered_exit

class ExitClock(unittest.TestCase):
    def test_short_session_and_offset(self):
        start='2025-07-03T09:30:00-04:00'
        close='2025-07-03T13:00:00-04:00'
        self.assertEqual(buffered_exit(start,close,12)['last_exit_utc'],'2025-07-03T16:48:00+00:00')
        self.assertEqual(buffered_exit(start,close,0)['last_exit_utc'],'2025-07-03T17:00:00+00:00')
        with self.assertRaises(ValueError):
            buffered_exit(start,close,211)

if __name__=='__main__':
    unittest.main()
