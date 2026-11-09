# DualSense input recovery on the LoongArch64 host

## 2026-09-24 diagnosis and validation

The USB DualSense (054c:0ce6) remained present on the host as `event15`, but
after a Waydroid container restart Android had no physical input node.
`persist.waydroid.uevent.whitelist=event15` survived the restart. Replaying
the specific device's `add` uevent restored Android recognition immediately.
Persisting the whitelist alone therefore does not guarantee restart recovery.

The host now runs `waydroid-dualsense.timer`. Every approximately 10 seconds,
after Android reports `sys.boot_completed=1`, the helper discovers the main
DualSense input node by vendor, product and device name. It updates the
whitelist for its current event number, removes previously managed numbers,
preserves unrelated whitelist entries, and replays `add` only if the container
node is absent or has the wrong device number. Motion sensors, touchpad and
headset nodes are excluded. Existing nodes are left alone.

Validation on `la64-root`:

- Python syntax and systemd unit verification passed (systemd also reported
  an unrelated existing auditd `/var/run` PIDFile warning).
- Timer is enabled and active; managed state is `["event15"]`.
- Removed only the container's `/dev/input/event15` to reproduce the missing
  node. The timer replayed `add` at 13:27:08 CST and restored the node within
  the 12-second observation window, without restarting Waydroid.
- `dumpsys input` then showed an enabled DualSense with
  `GAMEPAD | JOYSTICK`, controller number 1, the dedicated
  `Vendor_054c_Product_0ce6.kl` layout and joystick axes.
- Actual unplug/replug with a changed event number and a full host reboot
  were not exercised. In this run a five-second `getevent` observation saw
  no new events; button and in-game behavior still require user operation.

## Installation

Run from this repository on the build machine:

```sh
ssh la64-root 'install -d -m 0755 /usr/local/sbin'
scp scripts/restore-waydroid-dualsense.py la64-root:/usr/local/sbin/
scp configs/waydroid-dualsense/waydroid-dualsense.service \
    configs/waydroid-dualsense/waydroid-dualsense.timer \
    la64-root:/etc/systemd/system/
ssh la64-root 'chmod 0755 /usr/local/sbin/restore-waydroid-dualsense.py
systemctl daemon-reload
systemctl enable --now waydroid-dualsense.timer
systemctl start waydroid-dualsense.service'
```

The helper requires root, Python 3, LXC tools and access to host sysfs.
Its ownership state lives in `/var/lib/waydroid-dualsense/nodes.json`.
It does not start a stopped container. Runtime errors are recorded in
`journalctl -u waydroid-dualsense.service` and retried on the next timer tick.

## Disable automatic recovery

```sh
ssh la64-root 'systemctl disable --now waydroid-dualsense.timer
systemctl stop waydroid-dualsense.service'
```

Disabling the timer leaves the current whitelist and connected controller
alone. Before this helper was installed, the whitelist was `event15`.
No Android image or application data changes are required.
