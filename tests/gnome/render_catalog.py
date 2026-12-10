"""Load every saver in real WebKit and report uncaught JavaScript/resource errors."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gnome'))
from app import Application, Gtk, GLib, WebKit

out = Path(os.environ.get('AFTER_DARK_TEST_OUTPUT', '/tmp/gnome-after-dark-catalog'))
out.mkdir(parents=True, exist_ok=True)
temp = tempfile.TemporaryDirectory()
app = Application(str(Path(temp.name) / 'settings.json'))
queue = list(app.store.modules.values())
results = []
view = None
window = None
current = None
script = """window.testErrors=[];window.addEventListener('error',e=>testErrors.push(e.message||('Resource: '+e.target?.src)),true);window.addEventListener('unhandledrejection',e=>testErrors.push(String(e.reason)));"""


def next_module():
    global view, current
    if not queue:
        (out / 'results.json').write_text(json.dumps(results, indent=2))
        app.quit()
        return False
    if view:
        view.stop_loading()
        window.set_child(None)
    current = queue.pop(0)
    view = app.browser.view(current, app.store.data)
    view.get_user_content_manager().add_script(WebKit.UserScript.new(script, WebKit.UserContentInjectedFrames.TOP_FRAME, WebKit.UserScriptInjectionTime.START, None, None))
    view.connect('load-changed', loaded)
    view.connect('web-process-terminated', lambda *_: abort('WebKit process terminated'))
    window.set_child(view)
    return False


def abort(message):
    results.append({'id': current['id'], 'errors': [message]})
    (out / 'results.json').write_text(json.dumps(results, indent=2))
    app.quit()


def loaded(web, event):
    if event == WebKit.LoadEvent.FINISHED:
        GLib.timeout_add(750, inspect)


def inspect():
    js = "({ready:document.readyState,errors:window.testErrors||[],canvases:document.querySelectorAll('canvas').length,elements:[...document.querySelectorAll('*')].filter(e=>e.localName.startsWith('after-dark-')).map(e=>({tag:e.localName,defined:!!customElements.get(e.localName)}))})"
    view.evaluate_javascript(js, -1, None, None, None, inspected)
    return False


def inspected(web, response):
    try:
        data = json.loads(web.evaluate_javascript_finish(response).to_json(0))
        data['id'] = current['id']
        results.append(data)
        print(current['id'], 'OK' if not data['errors'] else data['errors'], flush=True)
        if current['id'] in ('toasters', 'fish', 'star-trek-space', 'star-trek-tribbles', 'warp', 'flying-toasters', 'draino'):
            web.get_snapshot(WebKit.SnapshotRegion.VISIBLE, WebKit.SnapshotOptions.NONE, None, snapshot)
        else:
            GLib.idle_add(next_module)
    except Exception as error:
        abort(str(error))


def snapshot(web, response):
    try:
        web.get_snapshot_finish(response).save_to_png(str(out / (current['id'] + '.png')))
        GLib.idle_add(next_module)
    except Exception as error:
        abort(str(error))


def start(*_):
    global window
    app.hold()
    window = Gtk.ApplicationWindow(application=app, title='After Dark — collection rendering test', default_width=800, default_height=600)
    window.present()
    GLib.idle_add(next_module)

app.connect('activate', start)
app.register(None)
app.activate()
GLib.timeout_add_seconds(240, lambda: abort('Collection rendering timed out'))
app.run(['render-catalog', 'daemon'])
errors = [r for r in results if r.get('errors') or r.get('ready') != 'complete' or any(not e['defined'] for e in r.get('elements', []))]
print(json.dumps({'loaded': len(results), 'failures': errors}, indent=2))
sys.exit(bool(errors) or len(results) != len(app.store.modules))
