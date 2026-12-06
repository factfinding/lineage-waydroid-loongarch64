#!/bin/bash
# On the device as root: make the machine look like one that never ran Waydroid
# or waydroid-desktop, so that the desktop installs from scratch. Nothing is
# deleted. Renamed to <path>.before-fresh-SUFFIX:
#   /var/lib/waydroid               Waydroid configuration, with the deploy backups
#   ~USER/.local/share/waydroid     Android data
#   /etc/waydroid-extra/images      image pair
#   ~USER/.config/Waydroid Desktop  control center state (when present)
#   ~USER/.local/state/waydroid-desktop
# The Android app launchers ~USER/.local/share/applications/waydroid.*.desktop
# move to ~USER/.local/share/waydroid-launchers.before-fresh-SUFFIX/.
# Stops the control center, the Android session and the container first and
# disables the container service. The packages stay installed; remove them
# afterwards with `apt-get remove waydroid-desktop waydroid`.
# fresh-restore.sh SUFFIX undoes all of it.
# fresh-aside.sh [SUFFIX=20261205 [USER=noctis]]
set -eu
suffix=${1:-20261205} user=${2:-noctis}
home=$(getent passwd "$user" | cut -d: -f6)
uid=$(id -u "$user")
system=(/var/lib/waydroid "$home/.local/share/waydroid" /etc/waydroid-extra/images)
state=("$home/.config/Waydroid Desktop" "$home/.local/state/waydroid-desktop")
apps=$home/.local/share/applications
launchers=$home/.local/share/waydroid-launchers.before-fresh-$suffix

stop_android() {
    local pattern main state
    pattern='^/usr/lib/waydroid-desktop/electron/electron (--software-ui )?/usr/lib/waydroid-desktop/shell$'
    main=$(pgrep -u "$user" -f "$pattern" | head -1 || true)
    if [ -n "$main" ]; then
        echo "关闭控制中心（PID $main）"
        kill "$main"
        for _ in $(seq 40); do kill -0 "$main" 2>/dev/null || break; sleep 0.5; done
        if kill -0 "$main" 2>/dev/null; then echo "控制中心没有退出，未做任何改动"; exit 1; fi
    fi
    if command -v waydroid >/dev/null; then
        runuser -u "$user" -- env XDG_RUNTIME_DIR=/run/user/$uid \
            DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus waydroid session stop 2>/dev/null || true
    fi
    for _ in $(seq 60); do
        state=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null || true)
        [ "$state" != RUNNING ] && [ "$state" != FROZEN ] && break
        sleep 1
    done
    if systemctl cat waydroid-container.service >/dev/null 2>&1; then
        systemctl stop waydroid-container.service
    fi
    if findmnt -rn -o TARGET | grep -E waydroid; then echo "还有 Waydroid 挂载，未做任何改动"; exit 1; fi
}

for path in "${system[@]}"; do
    [ -e "$path" ] || { echo "缺少 $path"; exit 1; }
done
for path in "${system[@]}" "${state[@]}"; do
    [ ! -e "$path.before-fresh-$suffix" ] || { echo "$path.before-fresh-$suffix 已存在"; exit 1; }
done
[ ! -e "$launchers" ] || { echo "$launchers 已存在"; exit 1; }
[ ! -e /var/lib/waydroid-desktop ] || { echo "/var/lib/waydroid-desktop 已存在（桌面程序装过）"; exit 1; }

stop_android
if systemctl is-enabled -q waydroid-container.service 2>/dev/null; then
    systemctl disable waydroid-container.service
fi
for path in "${system[@]}"; do mv -v -T "$path" "$path.before-fresh-$suffix"; done
for path in "${state[@]}"; do
    [ ! -e "$path" ] || runuser -u "$user" -- mv -v -T "$path" "$path.before-fresh-$suffix"
done
runuser -u "$user" -- mkdir "$launchers"
if [ -d "$apps" ]; then
    find "$apps" -maxdepth 1 -type f -name 'waydroid.*.desktop' -print0 |
        runuser -u "$user" -- xargs -0 -r mv -t "$launchers"
fi
echo "已挪开 $(find "$launchers" -type f | wc -l) 个应用启动器到 $launchers"
echo "完成。接着：sudo apt-get remove waydroid-desktop waydroid，再安装新的桌面程序。"
echo "恢复：sudo bash fresh-restore.sh $suffix"
