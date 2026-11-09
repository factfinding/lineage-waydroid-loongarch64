#!/usr/bin/env python3
"""Exercise a probe window using a real host mouse grab, with cursor feedback."""
import argparse
import fcntl
import json
import os
import pwd
import struct
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["click", "drag"])
parser.add_argument("--desktop-user", required=True)
parser.add_argument("--kwin-probe", required=True)
parser.add_argument("--start", type=int, nargs=2, required=True)
parser.add_argument("--end", type=int, nargs=2)
args = parser.parse_args()
user = pwd.getpwnam(args.desktop_user)
if os.geteuid() != 0:
    raise SystemExit("Run as root for /dev/uinput")
if args.action == "drag" and args.end is None:
    parser.error("drag requires --end")


def snapshot():
    return json.loads(subprocess.check_output([
        "runuser", "-u", args.desktop_user, "--", "env",
        f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{user.pw_uid}/bus",
        "python3", args.kwin_probe, "--cursor",
    ], text=True))


def check_target():
    windows = snapshot()["windows"]
    for window in windows:
        if window["active"] and "org.waydroid.seamlessprobe" in window["app"]:
            x, y = args.start
            if (window["x"] <= x < window["x"] + window["width"]
                    and window["y"] <= y < window["y"] + window["height"]):
                return
    raise RuntimeError("The target must be inside the active seamless probe window")


check_target()
with open("/dev/uinput", "wb", buffering=0) as dev:
    fcntl.ioctl(dev, 0x40045564, 1)  # EV_KEY
    fcntl.ioctl(dev, 0x40045565, 272)  # BTN_LEFT
    fcntl.ioctl(dev, 0x40045564, 2)  # EV_REL
    for axis in (0, 1):
        fcntl.ioctl(dev, 0x40045566, axis)  # REL_X/Y
    setup = struct.pack("HHHH80sI", 3, 0x1234, 0x5679, 1,
                        b"Waydroid seamless test mouse", 0)
    fcntl.ioctl(dev, 0x405c5503, setup)
    fcntl.ioctl(dev, 0x5501)

    def send(kind, code, value):
        dev.write(struct.pack("llHHi", 0, 0, kind, code, value))

    def sync():
        send(0, 0, 0)

    def step(delta):
        value = max(-100, min(100, round(delta / 2)))
        # Reach an exact pixel even when the remaining half-step rounds to zero.
        return value or (1 if delta > 0 else -1 if delta < 0 else 0)

    def move_to(target):
        for _ in range(40):
            cursor = snapshot()["cursor"]
            dx, dy = target[0] - cursor["x"], target[1] - cursor["y"]
            if dx == 0 and dy == 0:
                return
            # Feedback also works with host acceleration enabled.
            send(2, 0, step(dx))
            send(2, 1, step(dy))
            sync()
            time.sleep(0.04)
        raise RuntimeError("Could not position the host cursor")

    try:
        time.sleep(1)
        check_target()
        move_to(args.start)
        check_target()
        send(1, 272, 1)
        sync()
        time.sleep(0.4)
        if args.action == "drag":
            move_to(args.end)
    finally:
        send(1, 272, 0)
        sync()
        time.sleep(0.2)
        fcntl.ioctl(dev, 0x5502)
print(json.dumps(snapshot(), indent=2))
