#!/usr/bin/env python3
"""Restore the DualSense gamepad node after hotplug or a Waydroid restart."""

import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess


LXC = ["-P", "/var/lib/waydroid/lxc", "-n", "waydroid"]
PROPERTY = "persist.waydroid.uevent.whitelist"
STATE_DIR = Path("/var/lib/waydroid-dualsense")


def run(*args):
    return subprocess.run(
        args, check=True, text=True, capture_output=True, timeout=5
    ).stdout.strip()


def android(*args):
    return run("lxc-attach", *LXC, "--", *args)


def discover():
    devices = {}
    for event in Path("/sys/class/input").glob("event[0-9]*"):
        try:
            device = event / "device"
            if (device / "id/vendor").read_text().strip() != "054c":
                continue
            if (device / "id/product").read_text().strip() != "0ce6":
                continue
            # Exclude the separate motion sensor, touchpad and headset nodes.
            if (device / "name").read_text().strip() != (
                "Sony Interactive Entertainment DualSense Wireless Controller"
            ):
                continue
            devices[event.name] = event.resolve()
        except FileNotFoundError:
            continue  # Unplugged during enumeration; retry on the next tick.
    return devices


def reconcile():
    if run("lxc-info", *LXC, "-sH") != "RUNNING":
        return
    if android("/system/bin/getprop", "sys.boot_completed") != "1":
        return
    pid = int(run("lxc-info", *LXC, "-pH"))
    devices = discover()
    state_file = STATE_DIR / "nodes.json"
    previous = set(json.loads(state_file.read_text())) if state_file.exists() else set()
    current = android("/system/bin/getprop", PROPERTY)
    entries = [entry for entry in current.split(":") if entry and entry not in previous]
    desired = set(devices)
    updated = ":".join(dict.fromkeys(entries + sorted(desired)))

    # Record ownership before changing the property, so an interrupted update
    # can still remove stale managed entries on the next run.
    pending = STATE_DIR / "nodes.json.new"
    if previous != desired:
        pending.write_text(json.dumps(sorted(previous | desired)) + "\n")
        pending.replace(state_file)
    if updated != current:
        android("/system/bin/setprop", PROPERTY, updated)
        print(f"Updated DualSense whitelist: {updated}", flush=True)
    if previous != desired:
        pending.write_text(json.dumps(sorted(desired)) + "\n")
        pending.replace(state_file)

    for name, sysfs in devices.items():
        try:
            host = Path("/dev/input", name).stat()
            target = Path(f"/proc/{pid}/root/dev/input", name)
            try:
                guest = target.stat()
                present = stat.S_ISCHR(guest.st_mode) and guest.st_rdev == host.st_rdev
            except FileNotFoundError:
                present = False
            if not present:
                # Target only this gamepad; do not replay keyboard/mouse events.
                (sysfs / "uevent").write_text("add\n")
                print(f"Replayed add event for DualSense {name}", flush=True)
        except FileNotFoundError:
            continue


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run as root on the Waydroid host")
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE_DIR / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        reconcile()


if __name__ == "__main__":
    main()
