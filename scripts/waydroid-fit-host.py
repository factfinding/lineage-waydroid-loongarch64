#!/usr/bin/env python3
"""KWin placement helper for fit-waydroid-content.py; run in the desktop user's session."""
import json
import os
import sys
import tempfile

os.environ.setdefault('DBUS_SESSION_BUS_ADDRESS', f'unix:path=/run/user/{os.getuid()}/bus')
import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

package, width, height = sys.argv[1:]
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
loop = GLib.MainLoop()
result = []


class Receiver(dbus.service.Object):
    @dbus.service.method('org.waydroid.FitContent', in_signature='s', out_signature='')
    def record(self, payload):
        result.append(json.loads(str(payload)))
        loop.quit()


receiver_name = 'org.waydroid.FitContent.p' + str(os.getpid())
name = dbus.service.BusName(receiver_name, bus)
receiver = Receiver(bus, '/Fit')
script = '''
var packageName = %s, width = %s, height = %s, receiver = %s;
var windows = workspace.windowList ? workspace.windowList() : workspace.clientList();
var matches = windows.filter(function(w) {
    return String(w.resourceClass) === "waydroid." + packageName &&
        Math.round(w.frameGeometry.width) === width && Math.round(w.frameGeometry.height) === height;
});
var result = {matchedWindows: matches.length, moved: false};
if (matches.length === 1) {
    var w = matches[0], g = w.frameGeometry;
    result.active = w.active;
    var area = workspace.clientArea(KWin.WorkArea, w);
    result.before = {x:g.x, y:g.y, width:g.width, height:g.height};
    g.x = Math.max(area.x, Math.min(g.x, area.x + area.width - g.width));
    g.y = Math.max(area.y, Math.min(g.y, area.y + area.height - g.height));
    result.after = {x:g.x, y:g.y, width:g.width, height:g.height};
    result.moved = g.x !== result.before.x || g.y !== result.before.y;
    w.frameGeometry = g;
}
callDBus(receiver, "/Fit", "org.waydroid.FitContent", "record", JSON.stringify(result));
''' % (json.dumps(package), int(width), int(height), json.dumps(receiver_name))
api = dbus.Interface(bus.get_object('org.kde.KWin', '/Scripting'), 'org.kde.kwin.Scripting')
plugin = 'waydroid-fit-content-' + str(os.getpid())
with tempfile.NamedTemporaryFile(mode='w', suffix='.js') as js:
    js.write(script)
    js.flush()
    ident = bus.call_blocking('org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting',
                              'loadScript', 'ss', (js.name, plugin))
    if ident < 0:
        raise RuntimeError('KWin refused the placement script')
    try:
        dbus.Interface(bus.get_object('org.kde.KWin', '/' + str(ident)), 'org.kde.kwin.Script').run()
        GLib.timeout_add_seconds(5, lambda: (loop.quit(), False)[1])
        if not result:
            loop.run()
    finally:
        api.unloadScript(plugin)
if not result:
    raise RuntimeError('No placement response from KWin')
print(json.dumps(result[0]))
