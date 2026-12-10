#!/usr/bin/env python3
"""GNOME After Dark: native preferences, WebKit player and Mutter idle service."""
import argparse
import copy
import hashlib
import json
import mimetypes
import random
import sys
import tempfile
import time
from pathlib import Path

from core import APP_ID, ROOT, Settings, catalog, module_uri, resolve_uri


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', nargs='?', default='open',
                        choices=['open', 'launch', 'stop', 'daemon', 'quit', 'list', 'settings', 'set', 'check'])
    parser.add_argument('--config', help='Use an isolated settings file and application instance')
    parser.add_argument('--module', help='Explicit module ID for launch')
    parser.add_argument('--json', action='store_true', help='Machine-readable output')
    return parser.parse_args(argv)


# Informational commands do not require a graphical display or PyGObject.
def cli(args):
    settings = Settings(args.config)
    if args.command == 'list':
        modules = list(settings.modules.values())
        print(json.dumps(modules) if args.json else '\n'.join(f"{m['id']:28} {m['name']}" for m in modules))
    elif args.command == 'settings':
        print(json.dumps(settings.data, indent=2))
    elif args.command == 'set':
        settings.save(json.load(sys.stdin))
    else:
        return False
    return True


if __name__ == '__main__' and arguments().command in ('list', 'settings', 'set'):
    try:
        cli(arguments())
    except (ValueError, OSError) as error:
        print(f'After Dark: {error}', file=sys.stderr)
        sys.exit(1)
    sys.exit(0)

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('WebKit', '6.0')
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, WebKit

IDLE = ('org.gnome.Mutter.IdleMonitor', '/org/gnome/Mutter/IdleMonitor/Core', 'org.gnome.Mutter.IdleMonitor')
SESSION = ('org.gnome.SessionManager', '/org/gnome/SessionManager', 'org.gnome.SessionManager')
LOCK = ('org.gnome.ScreenSaver', '/org/gnome/ScreenSaver', 'org.gnome.ScreenSaver')


class Browser:
    def __init__(self):
        self.context = WebKit.WebContext.new()
        self.context.register_uri_scheme('afterdark', self.request)
        manager = self.context.get_security_manager()
        manager.register_uri_scheme_as_secure('afterdark')
        manager.register_uri_scheme_as_cors_enabled('afterdark')
        self.network = WebKit.NetworkSession.new_ephemeral()
        self.filter_dir = tempfile.TemporaryDirectory(prefix='gnome-after-dark-filter-')
        self.filters = WebKit.UserContentFilterStore.new(self.filter_dir.name)
        self.filter = None
        self.pending = []
        rules = [{'trigger': {'url-filter': '^https?://'}, 'action': {'type': 'block'}}]
        self.filters.save('offline', GLib.Bytes.new(json.dumps(rules).encode()), None, self.filter_ready)

    def filter_ready(self, store, result):
        try:
            self.filter = store.save_finish(result)
            for manager, view, uri in self.pending:
                manager.add_filter(self.filter)
                view.load_uri(uri)
            self.pending.clear()
        except GLib.Error as error:
            # Fail closed: no page is loaded if the offline filter cannot compile.
            print(f'Cannot initialize offline content filter: {error}', file=sys.stderr)

    def request(self, request):
        try:
            if request.get_http_method() != 'GET':
                raise ValueError('Unsupported request method.')
            path = resolve_uri(request.get_uri())
            data = GLib.Bytes.new(path.read_bytes())
            stream = Gio.MemoryInputStream.new_from_bytes(data)
            mime = 'text/javascript' if path.suffix in ('.js', '.mjs') else mimetypes.guess_type(path)[0] or 'application/octet-stream'
            request.finish(stream, data.get_size(), mime)
        except (OSError, ValueError) as error:
            request.finish_error(GLib.Error(str(error), Gio.io_error_quark(), Gio.IOErrorEnum.NOT_FOUND))

    def view(self, module, settings, audio=False):
        scripts = WebKit.UserContentManager.new()
        script = (ROOT / 'desktop/audio.js').read_text()
        script += '\nAfterDarkAudio.configure(' + json.dumps({'enabled': audio, 'muted': settings['muted'], 'volume': settings['volume']}) + ');'
        script += '\nAfterDarkAudio.register(' + json.dumps(module.get('audio', {})) + ');'
        scripts.add_script(WebKit.UserScript.new(script, WebKit.UserContentInjectedFrames.TOP_FRAME,
                                                 WebKit.UserScriptInjectionTime.START, None, None))
        policies = WebKit.WebsitePolicies(autoplay=WebKit.AutoplayPolicy.ALLOW)
        view = WebKit.WebView(web_context=self.context, network_session=self.network, user_content_manager=scripts, website_policies=policies)
        view.get_settings().set_media_playback_requires_user_gesture(False)
        view.get_settings().set_enable_html5_local_storage(False)
        view.set_background_color(Gdk.RGBA(red=0, green=0, blue=0, alpha=1))
        view.connect('context-menu', lambda *_: True)
        view.connect('decide-policy', self.policy)
        uri = module_uri(module, settings)
        if self.filter:
            scripts.add_filter(self.filter)
            view.load_uri(uri)
        else:
            self.pending.append((scripts, view, uri))
        return view

    @staticmethod
    def policy(view, decision, kind):
        if kind in (WebKit.PolicyDecisionType.NAVIGATION_ACTION, WebKit.PolicyDecisionType.NEW_WINDOW_ACTION):
            uri = decision.get_navigation_action().get_request().get_uri()
            if kind == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION or not uri.startswith('afterdark://bundle/'):
                decision.ignore()
                return True
        return False


class Preferences(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='After Dark', default_width=1120, default_height=780)
        self.owner = app
        self.draft = copy.deepcopy(app.store.data)
        self.baseline = copy.deepcopy(app.store.data)
        self.loading = False
        self.preview = None
        self.preview_timer = 0
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        header = Adw.HeaderBar()
        self.save_button = Gtk.Button(label='Apply', css_classes=['suggested-action'])
        self.save_button.connect('clicked', self.apply)
        header.pack_end(self.save_button)
        revert = Gtk.Button(label='Revert')
        revert.connect('clicked', self.revert)
        header.pack_start(revert)
        outer.append(header)
        self.status = Gtk.Label(wrap=True, xalign=0, margin_start=16, margin_end=16)
        outer.append(self.status)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, wide_handle=True)
        paned.set_vexpand(True)
        outer.append(paned)
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                          margin_start=12, margin_end=12, margin_top=12, margin_bottom=12)
        sidebar.set_size_request(270, -1)
        self.search = Gtk.SearchEntry(placeholder_text='Search screensavers')
        self.search.connect('search-changed', lambda *_: self.listbox.invalidate_filter())
        sidebar.append(self.search)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=['navigation-sidebar'])
        self.listbox.set_filter_func(lambda row: self.search.get_text().casefold() in row.search_text)
        self.rows = {}
        for module in sorted(app.store.modules.values(), key=lambda m: m['name'].casefold()):
            row = Gtk.ListBoxRow()
            row.module_id = module['id']
            row.search_text = (module['name'] + ' ' + module['edition'] + ' ' + module['id']).casefold()
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=8, margin_bottom=8, margin_start=8, margin_end=8)
            labels.append(Gtk.Label(label=module['name'], xalign=0, ellipsize=3))
            labels.append(Gtk.Label(label=module['edition'], xalign=0, css_classes=['dim-label', 'caption'], ellipsize=3))
            row.set_child(labels)
            self.listbox.append(row)
            self.rows[module['id']] = row
        self.listbox.connect('row-selected', self.selected)
        scroll.set_child(self.listbox)
        sidebar.append(scroll)
        paned.set_start_child(sidebar)
        content_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                          margin_start=24, margin_end=24, margin_top=16, margin_bottom=24)
        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.preview_box.set_size_request(-1, 250)
        content.append(self.preview_box)
        actions = Gtk.Box(spacing=8)
        launch = Gtk.Button(label='Fullscreen Preview', css_classes=['suggested-action'])
        launch.connect('clicked', lambda *_: app.launch(self.draft, explicit=self.draft['selected']))
        actions.append(launch)
        defaults = Gtk.Button(label='Module Defaults')
        defaults.connect('clicked', self.defaults)
        actions.append(defaults)
        content.append(actions)
        self.options_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        content.append(self.options_box)
        general = Adw.PreferencesGroup(title='Playback')
        self.switches = {}
        for key, title in [('showOnLock', 'Show on lock'), ('allMonitors', 'All monitors'), ('shuffle', 'Choose a random saver each time'), ('muted', 'Mute sound')]:
            row = Adw.SwitchRow(title=title, active=self.draft[key])
            if key == 'showOnLock':
                row.set_subtitle('Animate the lock-screen background. Requires the bundled Shell extension; unlock controls remain available.')
            row.connect('notify::active', self.toggle, key)
            general.add(row)
            self.switches[key] = row
        volume_row = Adw.ActionRow(title='Volume')
        self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, .05)
        self.volume.set_size_request(180, -1)
        self.volume.set_value(self.draft['volume'])
        self.volume.connect('value-changed', self.volume_changed)
        volume_row.add_suffix(self.volume)
        general.add(volume_row)
        content.append(general)
        idle = Adw.PreferencesGroup(title='Automatic screensaver', description='GNOME’s lock and blank-screen timers remain in control. Set this delay shorter than Blank Screen in GNOME Settings → Power.')
        self.enabled = Adw.SwitchRow(title='Start when idle', active=self.draft['enabled'])
        self.enabled.connect('notify::active', self.toggle, 'enabled')
        idle.add(self.enabled)
        delay = Adw.ActionRow(title='Start after (seconds)')
        self.delay = Gtk.SpinButton.new_with_range(10, 86400, 10)
        self.delay.set_valign(Gtk.Align.CENTER)
        self.delay.set_value(self.draft['idleSeconds'])
        self.delay.connect('value-changed', self.delay_changed)
        delay.add_suffix(self.delay)
        idle.add(delay)
        self.runtime_row = Adw.ActionRow(title='Session status')
        idle.add(self.runtime_row)
        self.status_timer = GLib.timeout_add_seconds(5, self.refresh_status)
        self.refresh_status()
        content.append(idle)
        content.append(Gtk.Label(label='Desktop-effect savers use a demo desktop. Show on lock requires the bundled GNOME Shell extension; GNOME still handles unlocking.', wrap=True, xalign=0, css_classes=['dim-label']))
        content_scroll.set_child(content)
        paned.set_end_child(content_scroll)
        paned.set_position(300)
        self.set_content(outer)
        self.listbox.select_row(self.rows[self.draft['selected']])
        self.connect('close-request', self.close_requested)
        self.update_dirty()

    def refresh_status(self):
        if not self.draft['enabled']:
            self.runtime_row.set_subtitle('Automatic activation is off.')
            return True
        def checked(value, error):
            if self.owner.preferences is not self:
                return
            if error:
                self.runtime_row.set_subtitle('GNOME idle integration is unavailable: ' + str(error))
            elif value[0]:
                self.runtime_row.set_subtitle('Paused by another application’s stay-awake request, such as Caffeine or video playback.')
            else:
                blank = Gio.Settings.new('org.gnome.desktop.session').get_uint('idle-delay')
                if blank and self.draft['idleSeconds'] >= blank:
                    self.runtime_row.set_subtitle('GNOME will blank first. Choose a shorter screensaver delay or adjust Blank Screen in GNOME Settings.')
                else:
                    self.runtime_row.set_subtitle('Ready. GNOME’s lock and blank-screen timers remain in control.')
        self.owner.call(SESSION, 'IsInhibited', GLib.Variant('(u)', (8,)), checked)
        return True

    def update_dirty(self):
        self.save_button.set_sensitive(self.draft != self.owner.store.data)
        self.status.set_text('Unapplied changes' if self.draft != self.owner.store.data else '')

    def toggle(self, row, _pspec, key):
        if not self.loading:
            self.draft[key] = row.get_active()
            self.update_dirty()

    def volume_changed(self, scale):
        if not self.loading:
            self.draft['volume'] = round(scale.get_value(), 2)
            self.update_dirty()

    def delay_changed(self, spin):
        if not self.loading:
            self.draft['idleSeconds'] = spin.get_value_as_int()
            self.update_dirty()

    def selected(self, _listbox, row):
        if row is None:
            return
        self.draft['selected'] = row.module_id
        self.make_options()
        self.refresh_preview()
        self.update_dirty()

    def make_options(self):
        child = self.options_box.get_first_child()
        if child:
            self.options_box.remove(child)
        module = self.owner.store.modules[self.draft['selected']]
        group = Adw.PreferencesGroup(title=module['name'], description=module['edition'])
        values = self.draft['modules'].get(module['id'], {})
        self.field_widgets = {}
        for field in module['fields']:
            name, value = field['name'], values.get(field['name'], field['default'])
            if field['type'] == 'boolean':
                row = Adw.SwitchRow(title=field['label'], active=value == 'yes')
                row.connect('notify::active', lambda w, _, key=name: self.option(key, 'yes' if w.get_active() else 'no'))
            elif field.get('editable'):
                row = Adw.EntryRow(title=field['label'], text=value)
                row.connect('changed', lambda w, key=name: self.option(key, w.get_text()))
            else:
                row = Adw.ComboRow(title=field['label'], model=Gtk.StringList.new(field['values']))
                row.set_selected(field['values'].index(value))
                row.connect('notify::selected', lambda w, _, key=name: self.option(key, w.get_selected_item().get_string()))
            group.add(row)
            self.field_widgets[name] = row
        if not module['fields']:
            group.add(Adw.ActionRow(title='This screensaver has no additional options'))
        self.options_box.append(group)

    def option(self, key, value):
        self.draft['modules'].setdefault(self.draft['selected'], {})[key] = value
        self.update_dirty()
        if self.preview_timer:
            GLib.source_remove(self.preview_timer)
        self.preview_timer = GLib.timeout_add(300, self.refresh_preview)

    def refresh_preview(self):
        self.preview_timer = 0
        if self.preview:
            self.preview.stop_loading()
            self.preview_box.remove(self.preview)
        self.preview = self.owner.browser.view(self.owner.store.modules[self.draft['selected']], self.draft)
        self.preview.set_vexpand(True)
        self.preview_box.append(self.preview)
        return False

    def defaults(self, *_):
        self.draft['modules'].pop(self.draft['selected'], None)
        self.make_options()
        self.refresh_preview()
        self.update_dirty()

    def apply(self, *_):
        try:
            if self.owner.store.data != self.baseline:
                raise ValueError('Settings changed elsewhere. Revert to load the latest settings before applying.')
            self.owner.store.save(self.draft)
            self.baseline = copy.deepcopy(self.owner.store.data)
            self.owner.sync_hold()
            self.owner.idle_latched = False
            self.update_dirty()
        except (OSError, ValueError) as error:
            self.status.set_text(str(error))

    def revert(self, *_):
        self.loading = True
        self.draft = copy.deepcopy(self.owner.store.data)
        self.baseline = copy.deepcopy(self.owner.store.data)
        for key, row in self.switches.items():
            row.set_active(self.draft[key])
        self.enabled.set_active(self.draft['enabled'])
        self.delay.set_value(self.draft['idleSeconds'])
        self.volume.set_value(self.draft['volume'])
        self.loading = False
        self.listbox.select_row(self.rows[self.draft['selected']])
        self.make_options()
        self.refresh_preview()
        self.update_dirty()

    def close_requested(self, *_):
        if self.draft != self.owner.store.data:
            dialog = Adw.MessageDialog(transient_for=self, heading='Discard unapplied changes?', body='Your saved settings will be kept.')
            dialog.add_response('cancel', 'Keep Editing')
            dialog.add_response('discard', 'Discard')
            dialog.set_response_appearance('discard', Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_close_response('cancel')
            dialog.connect('response', lambda _, response: self.discard_close() if response == 'discard' else None)
            dialog.present()
            return True
        self.cleanup()
        return False

    def discard_close(self):
        self.draft = copy.deepcopy(self.owner.store.data)
        self.close()

    def cleanup(self):
        GLib.source_remove(self.status_timer)
        if self.preview_timer:
            GLib.source_remove(self.preview_timer)
            self.preview_timer = 0
        if self.preview:
            self.preview.stop_loading()
            self.preview_box.remove(self.preview)
            self.preview = None
        self.owner.preferences = None


class Player(Gtk.ApplicationWindow):
    def __init__(self, app, module, settings, monitor, audio):
        super().__init__(application=app, title='After Dark Screensaver', decorated=False)
        self.owner = app
        self.started = time.monotonic()
        self.last_pointer = None
        self.web = app.browser.view(module, settings, audio)
        self.set_child(self.web)
        self.set_cursor_from_name('none')
        self.connect('close-request', lambda *_: (app.stop(), True)[1])
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect('key-pressed', lambda *_: (app.stop(), True)[1])
        self.add_controller(keys)
        click = Gtk.GestureClick()
        click.set_button(0)
        click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        click.connect('pressed', lambda *_: app.stop())
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        motion.connect('motion', self.motion)
        self.add_controller(motion)
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.BOTH_AXES)
        scroll.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        scroll.connect('scroll', lambda *_: (app.stop(), True)[1])
        self.add_controller(scroll)
        self.web.connect('web-process-terminated', lambda *_: app.stop())
        self.web.connect('load-failed', self.failed)
        self.fullscreen_on_monitor(monitor)
        self.present()

    def motion(self, _controller, x, y):
        old = self.last_pointer
        self.last_pointer = (x, y)
        if time.monotonic() - self.started > .6 and old and abs(x - old[0]) + abs(y - old[1]) > 2:
            self.owner.stop()

    def failed(self, _view, _event, uri, error):
        print(f'Unable to load screensaver {uri}: {error.message}', file=sys.stderr)
        self.owner.stop()
        return True


class Application(Adw.Application):
    def __init__(self, config=None):
        self.store = Settings(config)
        identity = APP_ID
        if config:
            identity += '.c' + hashlib.sha256(str(Path(config).resolve()).encode()).hexdigest()[:16]
        super().__init__(application_id=identity, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.preferences = None
        self.players = []
        self.daemon = False
        self.held = False
        self.busy = False
        self.idle_latched = False
        self.active_watch = 0
        self.last_error = None
        self.browser = None
        self.launch_generation = 0
        self.sleep_bus = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.browser = Browser()
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.lock_signal = self.bus.signal_subscribe(LOCK[0], LOCK[2], 'ActiveChanged', LOCK[1], None,
                                                    Gio.DBusSignalFlags.NONE, self.lock_changed)
        self.idle_signal = self.bus.signal_subscribe(IDLE[0], IDLE[2], 'WatchFired', IDLE[1], None,
                                                    Gio.DBusSignalFlags.NONE, self.activity)
        self.monitors = Gdk.Display.get_default().get_monitors()
        self.monitor_signal = self.monitors.connect('items-changed', lambda *_: self.stop())
        self.timer = GLib.timeout_add_seconds(2, self.tick)
        try:
            self.sleep_bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
            self.sleep_signal = self.sleep_bus.signal_subscribe(
                'org.freedesktop.login1', 'org.freedesktop.login1.Manager', 'PrepareForSleep',
                '/org/freedesktop/login1', None, Gio.DBusSignalFlags.NONE, self.lock_changed)
        except GLib.Error as error:
            self.report(error)
        self.sync_hold()

    def call(self, target, method, parameters, callback):
        def done(connection, result):
            try:
                value = connection.call_finish(result).unpack()
                callback(value, None)
            except GLib.Error as error:
                callback(None, error)
        self.bus.call(*target, method, parameters, None, Gio.DBusCallFlags.NONE, 1500, None, done)

    def do_command_line(self, command):
        try:
            args = arguments(command.get_arguments()[1:])
            if args.command == 'quit':
                self.stop()
                self.quit()
            elif args.command == 'stop':
                self.stop()
            elif args.command == 'launch':
                if args.module and args.module not in self.store.modules:
                    raise ValueError('Unknown screensaver: ' + args.module)
                self.launch(self.store.data, args.module)
            elif args.command == 'daemon':
                self.daemon = True
                self.sync_hold()
            elif args.command == 'open':
                if not self.preferences:
                    self.preferences = Preferences(self)
                self.preferences.present()
            else:
                raise ValueError('This command must run locally.')
        except (ValueError, OSError) as error:
            command.printerr(str(error) + '\n')
            return 1
        return 0

    def sync_hold(self):
        wanted = self.daemon or self.store.data['enabled']
        if wanted and not self.held:
            self.hold()
        if self.held and not wanted:
            self.release()
        self.held = wanted

    def launch(self, settings, explicit=None):
        if self.players or getattr(self, 'launch_pending', False):
            return
        self.launch_pending = True
        generation = self.launch_generation
        # Hold the application while the asynchronous lock check is in flight.
        self.hold()
        snapshot = copy.deepcopy(settings)
        def checked(value, error):
            self.launch_pending = False
            try:
                if error or value[0] or generation != self.launch_generation:
                    if error:
                        self.report(error)
                    return
                selected = explicit or snapshot['selected']
                if snapshot['shuffle'] and not explicit:
                    selected = random.choice([m['id'] for m in self.store.modules.values() if m['kind'] != 'css'])
                monitors = list(self.monitors)
                if not snapshot['allMonitors']:
                    surface = self.preferences.get_surface() if self.preferences else None
                    preferred = Gdk.Display.get_default().get_monitor_at_surface(surface) if surface else None
                    monitors = [preferred or monitors[0]] if monitors else []
                if self.preferences and self.preferences.preview:
                    self.preferences.preview.set_visible(False)
                for i, monitor in enumerate(monitors):
                    self.players.append(Player(self, self.store.modules[selected], snapshot, monitor, i == 0))
                self.call(IDLE, 'AddUserActiveWatch', None, self.watch_added)
            finally:
                self.release()
        self.call(LOCK, 'GetActive', None, checked)

    def watch_added(self, value, error):
        if error:
            self.report(error)
            return
        watch = value[0]
        if self.players:
            self.active_watch = watch
        else:
            self.call(IDLE, 'RemoveWatch', GLib.Variant('(u)', (watch,)), lambda *_: None)

    def activity(self, _bus, _sender, _path, _interface, _signal, parameters):
        if parameters.unpack()[0] == self.active_watch:
            self.active_watch = 0  # User-active watches remove themselves after firing.
            self.stop()

    def lock_changed(self, _bus, _sender, _path, _interface, _signal, parameters):
        if parameters.unpack()[0]:
            self.stop()
            self.idle_latched = True

    def stop(self):
        self.launch_generation += 1
        players, self.players = self.players, []
        for window in players:
            window.web.stop_loading()
            window.set_child(None)
            window.destroy()
        if self.active_watch:
            watch, self.active_watch = self.active_watch, 0
            self.call(IDLE, 'RemoveWatch', GLib.Variant('(u)', (watch,)), lambda *_: None)
        if self.preferences and self.preferences.preview:
            self.preferences.preview.set_visible(True)
        self.idle_latched = True

    def report(self, error):
        message = str(error)
        if message != self.last_error:
            print(message, file=sys.stderr)
            self.last_error = message

    def tick(self):
        if self.busy:
            return True
        try:
            fresh = self.store.read()
            if fresh != self.store.data:
                self.store.data = fresh
                self.sync_hold()
                self.idle_latched = False
        except (ValueError, OSError) as error:
            self.report(error)
            self.stop()
            return True
        if not self.store.data['enabled'] and not self.players:
            return True
        self.busy = True
        self.call(IDLE, 'GetIdletime', None, self.idle_result)
        return True

    def idle_result(self, value, error):
        if error:
            self.report(error)
            self.stop()
            self.busy = False
            return
        idle_ms = value[0]
        if idle_ms < self.store.data['idleSeconds'] * 1000:
            self.idle_latched = False
            self.busy = False
            return
        if self.idle_latched or self.players or not self.store.data['enabled']:
            self.busy = False
            return
        self.call(SESSION, 'IsInhibited', GLib.Variant('(u)', (8,)), self.inhibited_result)

    def inhibited_result(self, value, error):
        self.busy = False
        if error:
            self.report(error)
            return
        if not value[0]:
            self.idle_latched = True
            self.launch(self.store.data)

    def do_shutdown(self):
        self.stop()
        GLib.source_remove(self.timer)
        self.bus.signal_unsubscribe(self.lock_signal)
        self.bus.signal_unsubscribe(self.idle_signal)
        self.monitors.disconnect(self.monitor_signal)
        if self.sleep_bus:
            self.sleep_bus.signal_unsubscribe(self.sleep_signal)
        Adw.Application.do_shutdown(self)


def diagnostics(args):
    store = Settings(args.config)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    result = {'catalogModules': len(store.modules), 'gtk': f'{Gtk.get_major_version()}.{Gtk.get_minor_version()}',
              'webkit': f'{WebKit.get_major_version()}.{WebKit.get_minor_version()}', 'config': str(store.path)}
    success = True
    for name, target, method, params in [('idle', IDLE, 'GetIdletime', None), ('lock', LOCK, 'GetActive', None),
                                       ('inhibited', SESSION, 'IsInhibited', GLib.Variant('(u)', (8,)))]:
        try:
            result[name] = bus.call_sync(*target, method, params, None, Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
        except GLib.Error as error:
            result[name] = str(error)
            success = False
    result['blankAfterSeconds'] = Gio.Settings.new('org.gnome.desktop.session').get_uint('idle-delay')
    result['lockEnabled'] = Gio.Settings.new('org.gnome.desktop.screensaver').get_boolean('lock-enabled')
    print(json.dumps(result, indent=2))
    return 0 if success else 1


def main():
    try:
        args = arguments()
        if cli(args):
            return 0
        if args.command == 'check':
            return diagnostics(args)
        return Application(args.config).run(sys.argv)
    except (ValueError, OSError, GLib.Error) as error:
        print(f'After Dark: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
