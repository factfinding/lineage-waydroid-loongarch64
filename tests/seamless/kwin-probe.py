#!/usr/bin/env python3
"""Inspect Waydroid windows or exercise one probe window on the test desktop."""
import argparse
import json
import os
import tempfile

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["list", "focus", "close", "maximize", "restore",
                                      "fullscreen", "unfullscreen", "tile-left"],
                    default="list", nargs="?")
parser.add_argument("--id", default="")
parser.add_argument("--cursor", action="store_true")
args = parser.parse_args()
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
loop = GLib.MainLoop()
result = []


class Receiver(dbus.service.Object):
    @dbus.service.method("org.waydroid.SeamlessProbe", in_signature="s", out_signature="")
    def record(self, payload):
        result.append(json.loads(str(payload)))
        loop.quit()


receiver_name = "org.waydroid.SeamlessProbe.p" + str(os.getpid())
name = dbus.service.BusName(receiver_name, bus)
receiver = Receiver(bus, "/Probe")
script = """
var action = %s;
var target = %s;
var withCursor = %s;
var receiver = %s;
var windows = workspace.clientList ? workspace.clientList() : workspace.windowList();
var result = [];
for (var i = 0; i < windows.length; i++) {
    var w = windows[i];
    var cls = String(w.resourceClass);
    if (cls.indexOf("waydroid") < 0 && cls.indexOf("Waydroid") < 0) continue;
    var id = String(w.internalId);
    if (action !== "list" && id === target) {
        if (cls.indexOf("org.waydroid.seamlessprobe") < 0)
            throw new Error("Refusing to operate on a non-probe window");
        if (action === "focus") {
            if (workspace.clientList) workspace.activeClient = w;
            else workspace.activeWindow = w;
        }
        if (action === "close") w.closeWindow();
        if (action === "maximize") w.setMaximize(true, true);
        if (action === "restore") w.setMaximize(false, false);
        if (action === "fullscreen") w.fullScreen = true;
        if (action === "unfullscreen") w.fullScreen = false;
        if (action === "tile-left") {
            if (workspace.clientList) workspace.activeClient = w;
            else workspace.activeWindow = w;
            workspace.slotWindowQuickTileLeft();
        }
    }
    var g = w.frameGeometry;
    result.push({id: id, app: cls, caption: String(w.caption), active: w.active,
        minimized: w.minimized, fullscreen: w.fullScreen, resizeable: w.resizeable,
        minWidth: w.minSize.width, minHeight: w.minSize.height,
        maxWidth: w.maxSize.width, maxHeight: w.maxSize.height,
        x: g.x, y: g.y, width: g.width, height: g.height});
}
if (withCursor) result = {windows: result,
    cursor: {x: workspace.cursorPos.x, y: workspace.cursorPos.y}};
callDBus(receiver, "/Probe", "org.waydroid.SeamlessProbe",
    "record", JSON.stringify(result));
""" % (json.dumps(args.action), json.dumps(args.id), json.dumps(args.cursor),
       json.dumps(receiver_name))
api = dbus.Interface(bus.get_object("org.kde.KWin", "/Scripting"), "org.kde.kwin.Scripting")
plugin = "waydroid-seamless-probe-" + str(os.getpid())
with tempfile.NamedTemporaryFile(mode="w", suffix=".js") as js:
    js.write(script)
    js.flush()
    script_id = bus.call_blocking("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                                  "loadScript", "ss", (js.name, plugin))
    if script_id < 0:
        raise RuntimeError("KWin refused the probe script")
    try:
        obj = bus.get_object("org.kde.KWin", "/" + str(script_id))
        dbus.Interface(obj, "org.kde.kwin.Script").run()
        GLib.timeout_add_seconds(10, lambda: (loop.quit(), False)[1])
        if not result:
            loop.run()
    finally:
        api.unloadScript(plugin)
if not result:
    raise RuntimeError("No response from KWin")
print(json.dumps(result[0], indent=2))
