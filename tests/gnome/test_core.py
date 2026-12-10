import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gnome'))
from core import DEFAULTS, ROOT, Settings, catalog, module_uri, resolve_uri, validate


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'settings.json'
        self.modules = catalog()

    def test_every_default_and_choice(self):
        for module in self.modules.values():
            data = copy.deepcopy(DEFAULTS)
            data['selected'] = module['id']
            data['modules'][module['id']] = {f['name']: f['default'] for f in module['fields']}
            validate(data, self.modules)
            self.assertTrue(resolve_uri(module_uri(module, data)).is_file())
            for field in module['fields']:
                for value in ['yes', 'no'] if field['type'] == 'boolean' else field['values']:
                    data['modules'][module['id']][field['name']] = value
                    validate(data, self.modules)

    def test_atomic_roundtrip_false_and_unicode(self):
        store = Settings(self.path)
        data = copy.deepcopy(store.data)
        data['modules']['toasters-2'] = {'color': 'no'}
        data['allMonitors'] = False
        store.save(data)
        self.assertEqual(Settings(self.path).data, data)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(list(self.path.parent.glob('.settings-*')), [])

    def test_existing_settings_default_to_show_on_lock(self):
        old = copy.deepcopy(DEFAULTS)
        old.pop('showOnLock')
        old.update(selected='star-trek-final-frontier', muted=False, volume=.25)
        self.path.write_text(json.dumps(old))
        store = Settings(self.path)
        self.assertTrue(store.data['showOnLock'])
        self.assertEqual({k: v for k, v in store.data.items() if k != 'showOnLock'}, old)
        store.save(dict(store.data, showOnLock=False))
        self.assertFalse(Settings(self.path).data['showOnLock'])

    def test_conflict_and_corruption_do_not_overwrite(self):
        first, second = Settings(self.path), Settings(self.path)
        first.save(first.data)
        with self.assertRaises(ValueError):
            second.save(second.data)
        self.path.write_text('{broken')
        with self.assertRaises(ValueError):
            Settings(self.path)
        self.assertEqual(self.path.read_text(), '{broken')

    def test_bad_settings(self):
        for key, value in [('version', 2), ('version', True), ('enabled', 1), ('showOnLock', 'yes'), ('idleSeconds', 0),
                           ('idleSeconds', True), ('volume', float('nan')), ('volume', 2),
                           ('selected', '../escape'), ('modules', {'bogus': {}})]:
            data = copy.deepcopy(DEFAULTS)
            data[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate(data, self.modules)

    def test_content_containment(self):
        for uri in ['https://example.org', 'afterdark://evil/all/toasters.html',
                    'afterdark://bundle/all/../../LICENSE', 'afterdark://bundle/all/%2e%2e/../LICENSE',
                    'afterdark://bundle/desktop/catalog.json', 'afterdark://bundle/',
                    'afterdark://bundle/all/missing.html']:
            with self.subTest(uri=uri), self.assertRaises(ValueError):
                resolve_uri(uri)
        outside = Path(self.temp.name) / 'outside'
        outside.write_text('secret')
        root = Path(self.temp.name) / 'assets'
        (root / 'all').mkdir(parents=True)
        (root / 'all/link').symlink_to(outside)
        with self.assertRaises(ValueError):
            resolve_uri('afterdark://bundle/all/link', root)


if __name__ == '__main__':
    unittest.main()
