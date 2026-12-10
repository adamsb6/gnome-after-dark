"""Exercise real GNOME idle/inhibitor/activity D-Bus, without changing desktop settings."""
import json
from pathlib import Path
import sys
import tempfile
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gnome'))
from app import Application, IDLE, SESSION, GLib, Gio

temp = tempfile.TemporaryDirectory()
app = Application(str(Path(temp.name) / 'settings.json'))
results = []
errors = []
cookie = None


def sync(target, method, params=None):
    return app.bus.call_sync(*target, method, params, None, Gio.DBusCallFlags.NONE, 1500, None).unpack()


def user_activity():
    # A short-lived Mutter virtual pointer supplies actual input; it moves one
    # pixel and back, and neither types into nor clicks another application.
    service = 'org.gnome.Mutter.RemoteDesktop'
    path = sync((service, '/org/gnome/Mutter/RemoteDesktop', service), 'CreateSession')[0]
    target = (service, path, service + '.Session')
    try:
        sync(target, 'Start')
        sync(target, 'NotifyPointerMotionRelative', GLib.Variant('(dd)', (1., 0.)))
        sync(target, 'NotifyPointerMotionRelative', GLib.Variant('(dd)', (-1., 0.)))
    finally:
        sync(target, 'Stop')


def later(seconds, fn):
    def call():
        try:
            fn()
        except Exception as error:
            traceback.print_exc()
            errors.append(str(error))
            cleanup()
        return False
    GLib.timeout_add(int(seconds * 1000), call)


def start(*_):
    global cookie
    app.hold()
    settings = dict(app.store.data, enabled=True, idleSeconds=10)
    app.store.save(settings)
    cookie = sync(SESSION, 'Inhibit', GLib.Variant('(susu)', ('gnome-after-dark-test', 0, 'Testing screensaver inhibitor behavior', 8)))[0]
    user_activity()
    later(12, inhibited)


def inhibited():
    global cookie
    assert sync(SESSION, 'IsInhibited', GLib.Variant('(u)', (8,)))[0]
    assert not app.players, 'Saver appeared despite an idle inhibitor'
    results.append('SessionManager idle inhibitor prevented playback')
    sync(SESSION, 'Uninhibit', GLib.Variant('(u)', (cookie,)))
    cookie = None
    later(1, released)


def released():
    if sync(SESSION, 'IsInhibited', GLib.Variant('(u)', (8,)))[0]:
        raise RuntimeError('Another application is inhibiting idle; cannot test live activation')
    user_activity()
    app.idle_latched = False
    later(13, activated)


def activated():
    assert app.players, 'Mutter idle time did not activate playback (user activity can interrupt this test)'
    assert all(w.is_fullscreen() for w in app.players)
    results.append('Real Mutter idle counter activated fullscreen playback')
    user_activity()
    later(1, dismissed)


def dismissed():
    assert not app.players, 'User-active notification did not dismiss playback'
    results.append('Real Mutter user-active watch dismissed playback')
    cleanup()


def cleanup():
    global cookie
    if cookie is not None:
        sync(SESSION, 'Uninhibit', GLib.Variant('(u)', (cookie,)))
        cookie = None
    app.quit()

app.connect('activate', lambda *_: later(.1, start))
app.register(None)
app.activate()
later(40, lambda: (_ for _ in ()).throw(RuntimeError('Idle smoke timed out')))
app.run(['idle-smoke', 'daemon'])
print(json.dumps({'results': results, 'errors': errors}, indent=2))
sys.exit(bool(errors))
