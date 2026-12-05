# waydroid-desktop installer on clean virtual machines (2026-12-01 to 12-05)

Release validation of waydroid-desktop 0.9.x with the v0.3.0 image pairs on
two KVM guests of the AOSC test host, both with the AOSC 4 KiB-page kernel,
4 vCPUs, 6 GiB and software rendering:

- `aosc-desktop-test`: the AOSC OS desktop tarball of 2026-10-17. It has no
  Plasma Wayland session, so the desktop runs Android in a nested Weston
  (X11 compatibility mode).
- `debian-loong64-test`: Debian forky/loong64 with Plasma Wayland, the main
  path (Android applications as desktop windows).

The VM passwords are generated when a VM is configured and kept only on the
host (`credentials.txt`, root, 0600). Logs and screenshots stay outside Git on
the dev box, under `logs/release-v0.3.0/`.

## Scripts

- VM setup and access: `aosc-vm-disk.sh`, `aosc-vm-config.sh`,
  `aosc-vm-define.sh`, `aosc-vm-reset.sh`, `debian-vm-reset.sh`,
  `debian-vm-kernel.sh`, `vm.sh`, `click.sh`, `scroll.sh`, `d8-click.sh`,
  `a8-click.sh`, `t0-*.sh`, `d0-awake.sh`, `d1-prepare.sh`.
- AOSC X11 (`t1`-`t11`): packaging and the 4 KiB kernel, the installer with
  downloaded and local images, display and session state, the nested Weston
  crash (`t5-weston.sh`, `weston-repro.sh`) and its recovery (`t6-*`), the
  battery, idle freezing, launching while paused, upgrades, image swaps and
  the keyguard (`t10-*`, `t11-*`).
- Debian Wayland (`d2`-`d8`): first boot, new installs over moved-aside data
  (`d3-fresh.sh`, nothing deleted), setup wizard and provisioning logs
  (`d4`, `d5*`), the Watchdog reproduction (`d6`), and the final pair
  (`d8-put.sh`, `d8-verify.sh`, `d8-extra.sh`, `d8-freeze.sh`,
  `d8-tzfollow.sh`, `d8-upgrade.sh`).
- AOSC with the final pair over existing data: `a8-prepare.sh`,
  `a8-verify.sh`, `a8-probe.sh`.

## Findings

| Finding | Fixed in |
| --- | --- |
| Weston 16's desktop shell crashed on the first click after its idle sleep, and the session stayed bound to the dead display | waydroid-desktop `b2a0231` (`--idle-time=0`, restart a session left on a dead display) |
| While Android was paused, the app center lost its list and 打开 Android 桌面 did nothing | waydroid-desktop `f6c4398` |
| Applications opened from the host were paused at once and showed no window: Android booted to a swipe keyguard | device/waydroid/waydroid `cf10169` |
| The setup wizard warned about a low battery on a host without a battery | hardware/waydroid `877c71c`, device/waydroid/waydroid `60e93b1` |
| Android was suspended again before the window of the application that resumed it appeared | frameworks/base `1e0c35341` |
| New installs start without the setup wizard | waydroid-desktop `58c1d87`, `a992aaf` |
| With Google's wizard skipped, the LineageOS wizard started as home and left the status bar disabled | packages/apps/SetupWizard `f77f7aca` |
| Frozen time counted: the Watchdog restarted system_server after a long pause, and service and broadcast timeouts raised ANR dialogs | frameworks/base `29845670e` |
| Google's setup wizard set America/Los_Angeles a few minutes after the first boot | frameworks/base `b66f8a30e`, waydroid-desktop `e394f74` |
| Saving only the time zone on a new install wrote the unset window and cursor switches and asked for a restart | waydroid-desktop `4f8d1aa` |

## Final pair (system `80406dd6`, vendor `5ba291c7`)

- Debian, new install (`d8-verify.sh d8 300 240 1200`): Android booted in
  339 s without the setup wizard. It paused with no window open and stayed
  paused for 300 s; an application opened from the app center then showed
  its window, system_server kept its PID, and dropbox had no ANR or
  watchdog entry. Google's setup wizard still set America/Los_Angeles at its
  deferred step, and Android was back on Asia/Shanghai within a minute. A
  92 s manual freeze logged `Watchdog: Not running for 77487 ms, not
  counted`. With the host zone property set to Europe/Berlin, Android
  followed in 43 s.
- AOSC, over the data of the December 3 install (`a8-verify.sh a8 300`):
  Android booted in 255 s with no keyguard and paused 88 s later. After
  300 s paused, 文件 opened in the Weston window, system_server kept its PID,
  the Watchdog logged `Not running for 371555 ms, not counted`, and no new
  dropbox entry appeared. This VM has no `/etc/localtime`: 跟随主机时区 stays
  off and refuses to turn on ("无法确定主机时区").

## Test limits

- The libvirt firewall rejects guest-to-host connections, so files reached
  the Debian VM over SSH or a read-only disk.
- A control center run as a systemd service stops Android when it exits; a
  control center started over root's SSH session is refused by polkit. Start
  it with `systemd-run --user --scope` (`t11-relaunch.sh`), as a menu does.
- While Android is paused, the app center shows an extra hint row and the
  cards move down. Clicks at fixed coordinates right after a page switch can
  land before the page is drawn.
- The Android system log buffer rotates within minutes. Read it right after
  a thaw (`d8-freeze.sh`).
