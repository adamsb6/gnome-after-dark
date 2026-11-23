import importlib.util
from pathlib import Path
import unittest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('integration', root / 'desktop/integration.py')
integration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(integration)


class IntegrationTests(unittest.TestCase):
    def test_changes_only_the_launcher_and_retains_lock_guard(self):
        source = 'prefix\nrunProcess(p, "screensaver", "[[ $(omarchy-shell lock isLocked 2>/dev/null) == \\"true\\" ]] || omarchy-launch-screensaver")\nsuffix\n'
        result = integration.patched_service(source)
        self.assertEqual(result.replace('omarchy-after-dark launch', 'omarchy-launch-screensaver'), source)
        self.assertIn('lock isLocked', result)

    def test_refuses_changed_or_ambiguous_upstream(self):
        for source in ['', 'omarchy-launch-screensaver', '|| omarchy-launch-screensaver"' * 2]:
            with self.assertRaises(ValueError):
                integration.patched_service(source)


if __name__ == '__main__':
    unittest.main()
