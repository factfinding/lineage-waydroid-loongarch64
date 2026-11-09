#!/usr/bin/env python3
"""Type a test marker through the host keyboard, only into an active probe window."""
import argparse
import fcntl
import json
import os
import pwd
import struct
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("--desktop-user", required=True)
parser.add_argument("--kwin-probe", required=True)
args = parser.parse_args()
user = pwd.getpwnam(args.desktop_user)
if os.geteuid() != 0:
    raise SystemExit("Run as root for /dev/uinput")


def check_focus():
    windows = json.loads(subprocess.check_output([
        "runuser", "-u", args.desktop_user, "--", "env",
        f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{user.pw_uid}/bus",
        "python3", args.kwin_probe,
    ], text=True))
    if not any(w["active"] and "org.waydroid.seamlessprobe" in w["app"] for w in windows):
        raise RuntimeError("The active window is not the seamless test app")


check_focus()
# Linux uinput API. The marker 'asd' uses the standard A/S/D scan codes.
with open("/dev/uinput", "wb", buffering=0) as dev:
    fcntl.ioctl(dev, 0x40045564, 1)  # UI_SET_EVBIT, EV_KEY
    for key in range(1, 249):
        fcntl.ioctl(dev, 0x40045565, key)  # UI_SET_KEYBIT
    setup = struct.pack("HHHH80sI", 3, 0x1234, 0x5678, 1,
                        b"Waydroid seamless test keyboard", 0)
    fcntl.ioctl(dev, 0x405c5503, setup)  # UI_DEV_SETUP
    fcntl.ioctl(dev, 0x5501)  # UI_DEV_CREATE
    try:
        time.sleep(1)
        check_focus()
        for key in (30, 31, 32, 28):
            for value in (1, 0):
                dev.write(struct.pack("llHHi", 0, 0, 1, key, value))
                dev.write(struct.pack("llHHi", 0, 0, 0, 0, 0))
                time.sleep(0.05)
        time.sleep(0.2)
    finally:
        fcntl.ioctl(dev, 0x5502)  # UI_DEV_DESTROY
print("Sent host keyboard marker: asd + Enter (commit IME text)")
