"""Minimal D-Bus fixture for GUI CI without GNOME (never used by the app)."""
from gi.repository import Gio, GLib


class FakeDesktop:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.names = []
        self.objects = []
        for name, path, methods in [
            ('org.gnome.ScreenSaver', '/org/gnome/ScreenSaver', '<method name="GetActive"><arg type="b" direction="out"/></method>'),
            ('org.gnome.Mutter.IdleMonitor', '/org/gnome/Mutter/IdleMonitor/Core', '<method name="GetIdletime"><arg type="t" direction="out"/></method><method name="AddUserActiveWatch"><arg type="u" direction="out"/></method><method name="RemoveWatch"><arg type="u" direction="in"/></method>'),
            ('org.gnome.SessionManager', '/org/gnome/SessionManager', '<method name="IsInhibited"><arg type="u" direction="in"/><arg type="b" direction="out"/></method>'),
        ]:
            node = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{name}">{methods}</interface></node>')
            self.objects.append(self.bus.register_object(path, node.interfaces[0], self.call, None, None))
            self.names.append(Gio.bus_own_name_on_connection(self.bus, name, Gio.BusNameOwnerFlags.NONE, None, None))

    def call(self, _bus, _sender, _path, _interface, method, _parameters, invocation):
        values = {'GetActive': GLib.Variant('(b)', (False,)), 'GetIdletime': GLib.Variant('(t)', (0,)),
                  'AddUserActiveWatch': GLib.Variant('(u)', (1,)), 'RemoveWatch': GLib.Variant('()', ()),
                  'IsInhibited': GLib.Variant('(b)', (False,))}
        invocation.return_value(values[method])
