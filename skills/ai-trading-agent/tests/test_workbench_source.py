from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from workbench_source import source_for

class WorkbenchSource(unittest.TestCase):
    def test_reads_implementation_without_runtime_dependencies(self):
        scripts=next(Path(p) for p in sys.path if (Path(p)/'quant_workbench.py').is_file())
        result=source_for('risk.option',scripts)
        self.assertEqual(result['function'],'european_option')
        self.assertEqual(result['module'],'multi_asset_risk.py')
        self.assertIn('def european_option(',result['source'])
        self.assertFalse(result['runtime_execution_observed'])
        self.assertGreater(result['line_end'],result['line_start'])
        with self.assertRaises(ValueError):
            source_for('fiction.absent',scripts)

if __name__=='__main__':
    unittest.main()
