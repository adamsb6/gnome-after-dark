import importlib.util
from pathlib import Path
import unittest
import tempfile
import json

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('integration', root / 'desktop/integration.py')
integration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(integration)


class IntegrationTests(unittest.TestCase):
    def test_timeout_updates_only_the_screensaver_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'shell.json'
            original = {'idle': {'screensaver': 150, 'lock': 600}, 'bar': {'layout': {'right': ['clock']}}}
            path.write_text(json.dumps(original))
            integration.set_timeout(300, path)
            original['idle']['screensaver'] = 300
            self.assertEqual(json.loads(path.read_text()), original)
            self.assertEqual(integration.read_timeout(path), 300)
            with self.assertRaises(ValueError):
                integration.set_timeout(-1, path)
            self.assertEqual(json.loads(path.read_text()), original)

    def test_changes_only_the_launcher_and_monitor_and_retains_lock_guard(self):
        source = 'prefix\nrunProcess(p, "screensaver", "[[ $(omarchy-shell lock isLocked 2>/dev/null) == \\"true\\" ]] || omarchy-launch-screensaver")\n' + integration.MONITOR + '\nsuffix\n'
        result = integration.patched_service(source)
        self.assertEqual(result.replace('omarchy-after-dark launch --idle', 'omarchy-launch-screensaver').replace(integration.RELOADABLE_MONITOR, integration.MONITOR), source)
        self.assertIn('|| omarchy-after-dark launch --idle"', result)
        self.assertIn('lock isLocked', result)

    def test_refuses_changed_or_ambiguous_upstream(self):
        for source in ['', 'omarchy-launch-screensaver', '|| omarchy-launch-screensaver"' * 2]:
            with self.assertRaises(ValueError):
                integration.patched_service(source)


if __name__ == '__main__':
    unittest.main()
