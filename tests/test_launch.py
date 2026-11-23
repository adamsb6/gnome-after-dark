import importlib.util
from pathlib import Path
import unittest
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))

spec = importlib.util.spec_from_file_location('launch', Path(__file__).resolve().parents[1] / 'desktop/launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


class LaunchTests(unittest.TestCase):
    def test_preserves_an_existing_special_workspace(self):
        self.assertEqual(launch.workspace_for({'name': 'eDP-1', 'specialWorkspace': {'name': 'special:scratchpad'}}), 'special:scratchpad')

    def test_uses_a_safe_workspace_for_complex_names(self):
        self.assertEqual(launch.workspace_for({'name': 'DP-2', 'specialWorkspace': {'name': 'special:work space'}}), 'special:screensaver-DP-2')
        self.assertEqual(launch.workspace_for({'name': 'DP-2', 'specialWorkspace': {'name': 'special:x]; touch /tmp/nope'}}), 'special:screensaver-DP-2')

    def test_rejects_an_output_with_rule_delimiters(self):
        with self.assertRaises(ValueError):
            launch.workspace_for({'name': 'DP-1]; arbitrary command'})


if __name__ == '__main__':
    unittest.main()
