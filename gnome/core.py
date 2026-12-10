"""Display-independent catalog, settings and local-content policy."""
import copy
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlencode, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
APP_ID = 'io.github.adamsb6.GnomeAfterDark'
DEFAULTS = {'version': 1, 'selected': 'toasters', 'enabled': False,
            'idleSeconds': 120, 'allMonitors': True, 'shuffle': False,
            'showOnLock': True, 'muted': True, 'volume': 0.7, 'modules': {}}


def catalog(root=ROOT):
    return {m['id']: m for m in json.loads((root / 'desktop/catalog.json').read_text())['modules']}


def validate(value, modules):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise ValueError('Settings must contain exactly the documented version 1 fields.')
    if type(value['version']) is not int or value['version'] != 1:
        raise ValueError('Unsupported settings version.')
    if not isinstance(value['selected'], str) or value['selected'] not in modules:
        raise ValueError('Unknown selected screensaver.')
    for key in ('enabled', 'allMonitors', 'shuffle', 'muted', 'showOnLock'):
        if type(value[key]) is not bool:
            raise ValueError(f'{key} must be a boolean.')
    if type(value['idleSeconds']) is not int or not 10 <= value['idleSeconds'] <= 86400:
        raise ValueError('Idle time must be between 10 seconds and 24 hours.')
    if type(value['volume']) not in (int, float) or not 0 <= value['volume'] <= 1:
        raise ValueError('Volume must be between zero and one.')
    if not isinstance(value['modules'], dict):
        raise ValueError('Module settings must be an object.')
    for module_id, options in value['modules'].items():
        if module_id not in modules or not isinstance(options, dict):
            raise ValueError('Unknown module or invalid options.')
        fields = {f['name']: f for f in modules[module_id]['fields']}
        for key, val in options.items():
            if key not in fields or not isinstance(val, str) or len(val) > 4096:
                raise ValueError('Unknown field or invalid value.')
            f = fields[key]
            allowed = ['yes', 'no'] if f['type'] == 'boolean' else f['values']
            if not f.get('editable') and val not in allowed:
                raise ValueError(f'Invalid {module_id}/{key}: {val}')
    return copy.deepcopy(value)


class Settings:
    def __init__(self, path=None, root=ROOT):
        self.path = Path(path) if path else Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'gnome-after-dark/settings.json'
        self.modules = catalog(root)
        self.saved = None
        self.data = self.read()

    def read(self):
        if not self.path.exists():
            self.saved = None
            return copy.deepcopy(DEFAULTS)
        if self.path.stat().st_size > 1024 * 1024:
            raise ValueError('Settings file is too large.')
        raw = self.path.read_text()
        value = json.loads(raw)
        # Migrate existing version-1 files without changing any saved preferences.
        if isinstance(value, dict) and 'showOnLock' not in value:
            value = dict(value, showOnLock=True)
        result = validate(value, self.modules)
        self.saved = raw
        return result

    def save(self, value):
        value = validate(value, self.modules)
        current = self.path.read_text() if self.path.exists() else None
        if current != self.saved:
            raise ValueError('Settings changed elsewhere. Reopen settings before saving.')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(value, indent=2) + '\n'
        fd, name = tempfile.mkstemp(prefix='.settings-', dir=self.path.parent)
        try:
            with os.fdopen(fd, 'w') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        self.saved, self.data = raw, value


def module_uri(module, settings):
    options = {f['name']: f['default'] for f in module['fields']}
    options.update(settings['modules'].get(module['id'], {}))
    return 'afterdark://bundle/' + module['file'] + '?' + urlencode(options)


def resolve_uri(uri, root=ROOT):
    parsed = urlsplit(uri)
    if parsed.scheme != 'afterdark' or parsed.netloc != 'bundle':
        raise ValueError('Only bundled content is allowed.')
    path = (root / unquote(parsed.path).lstrip('/')).resolve()
    relative = path.relative_to(root.resolve())
    if not relative.parts or relative.parts[0] not in ('all', 'img', 'fonts') or not path.is_file():
        raise ValueError('Content is outside the asset collection.')
    return path
