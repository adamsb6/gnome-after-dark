"""Run the real GTK/WebKit UI on the current display, using isolated settings."""
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gnome'))
from app import Application, Preferences, GLib, Gtk, Gdk, WebKit
import gi
gi.require_version("Graphene", "1.0")
from gi.repository import Graphene

out = Path(os.environ.get('AFTER_DARK_TEST_OUTPUT', '/tmp/gnome-after-dark-smoke'))
out.mkdir(parents=True, exist_ok=True)
if os.environ.get('GNOME_AFTER_DARK_FAKE_DESKTOP') == '1':
    from fake_desktop import FakeDesktop
    desktop_fixture = FakeDesktop()

temp = tempfile.TemporaryDirectory()
app = Application(str(Path(temp.name) / 'settings.json'))
errors = []
results = []


def fail(error):
    errors.append(str(error))
    traceback.print_exc()
    app.quit()


def later(seconds, callback):
    def guarded():
        try:
            callback()
        except Exception as error:
            fail(error)
        return False
    GLib.timeout_add(int(seconds * 1000), guarded)


def evaluate(view, script, callback):
    def done(web, result):
        try:
            value = web.evaluate_javascript_finish(result)
            callback(json.loads(value.to_json(0)))
        except Exception as error:
            fail(error)
    view.evaluate_javascript(script, -1, None, None, None, done)


def snapshot(web, name, callback):
    def done(view, result):
        try:
            surface = view.get_snapshot_finish(result)
            surface.save_to_png(str(out / name))
            callback()
        except Exception as error:
            fail(error)
    web.get_snapshot(WebKit.SnapshotRegion.VISIBLE, WebKit.SnapshotOptions.NONE, None, done)


def start(*_):
    app.hold()
    app.preferences = Preferences(app)
    app.preferences.present()
    app.test_paintable = Gtk.WidgetPaintable.new(app.preferences)
    later(4, first_frame)


def first_frame():
    evaluate(app.preferences.preview, "({ready:document.readyState, canvas:!!document.querySelector('after-dark-toasters canvas'), body:document.body.innerHTML.length})", checked_frame)


def checked_frame(result):
    assert result['ready'] == 'complete' and result['canvas'], result
    # The canvas is inside the custom element's light DOM in these modules.
    results.append({'initialDocument': result})
    widget = app.preferences
    paintable = app.test_paintable
    shot = Gtk.Snapshot.new()
    paintable.snapshot(shot, widget.get_width(), widget.get_height())
    node = shot.to_node()
    rect = Graphene.Rect().init(0, 0, widget.get_width(), widget.get_height())
    widget.get_renderer().render_texture(node, rect).save_to_png(str(out / 'preferences.png'))
    snapshot(app.preferences.preview, 'toasters.png', controls)


def controls():
    prefs = app.preferences
    prefs.search.set_text('Star Trek')
    prefs.listbox.invalidate_filter()
    visible = [r for r in prefs.rows.values() if r.get_child_visible()]
    assert len(visible) == 16, len(visible)
    prefs.search.set_text('')
    prefs.listbox.invalidate_filter()
    prefs.listbox.select_row(prefs.rows['toasters-2'])
    prefs.field_widgets['color'].set_active(False)
    prefs.apply()
    assert app.store.data['modules']['toasters-2']['color'] == 'no'
    prefs.field_widgets['color'].set_active(True)
    prefs.revert()
    assert not prefs.field_widgets['color'].get_active()
    results.append({'searchResults': len(visible), 'applyRevert': True})
    app.launch(prefs.draft, 'toasters')
    later(4, fullscreen)


def fullscreen():
    assert len(app.players) == app.monitors.get_n_items(), len(app.players)
    assert all(w.is_fullscreen() for w in app.players)
    results.append({'fullscreenWindows': len(app.players), 'monitors': [m.get_geometry().width for m in app.monitors]})
    snapshot(app.players[0].web, 'fullscreen.png', dismiss)


def dismiss():
    app.players[0].motion(None, 10, 10)
    app.players[0].motion(None, 30, 30)
    assert not app.players
    results.append({'motionDismissedAll': True})
    # Exercise the same GNOME lock signal callback without locking the user's session.
    app.launch(app.store.data, 'star-trek-space')
    later(3, lock_callback)


def lock_callback():
    assert app.players
    app.lock_changed(None, None, None, None, None, GLib.Variant('(b)', (True,)))
    assert not app.players
    results.append({'lockSignalDismissal': True})
    settings = dict(app.store.data, muted=False, volume=0.)
    app.launch(settings, 'star-trek-final-frontier')
    later(4, audio_check)


def audio_check():
    assert app.players
    evaluate(app.players[0].web, '({status:AfterDarkAudio.status(), cues:AfterDarkAudio.catalog().map(c=>c.id), narration:AfterDarkAudio.isPlaying(1005)})', audio_result)


def audio_result(playback):
    assert playback['cues'] == ['1005'] and playback['narration'], playback
    result = playback['status']
    assert result['enabled'] and not result['muted'] and result['decoded'] > 0 and result['cacheBytes'] > 0 and result['active'] > 0 and not result['error'], result
    results.append({'audioDecode': result})
    app.players[0].web.evaluate_javascript("window.blocked=null;fetch('https://example.invalid/blocked').then(()=>window.blocked=false).catch(()=>window.blocked=true)", -1, None, None, None, None)
    later(1, offline_check)


def offline_check():
    evaluate(app.players[0].web, 'window.blocked', offline_result)


def offline_result(result):
    assert result is True, result
    results.append({'externalResourcesBlocked': True})
    app.stop()
    app.preferences.discard_close()
    app.quit()

app.connect('activate', start)
# Use activate directly because this test supplies no command-line dispatch.
app.register(None)
app.activate()
later(40, lambda: fail(RuntimeError('GUI smoke timeout')))
loop = GLib.MainLoop()
app.connect('shutdown', lambda *_: loop.quit())
# GApplication.run owns the lifetime and emits shutdown.
app.run(['gui-smoke', 'daemon'])
(out / 'results.json').write_text(json.dumps({'results': results, 'errors': errors}, indent=2))
print(json.dumps({'results': results, 'errors': errors}, indent=2))
sys.exit(bool(errors))
