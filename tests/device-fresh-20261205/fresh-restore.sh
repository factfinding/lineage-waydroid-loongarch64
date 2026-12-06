#!/bin/bash
# On the device as root: undo fresh-aside.sh. Nothing is deleted.
# If waydroid was removed and the new install never put it back, installs the
# runtime bundled in waydroid-desktop first. Stops the control center, the
# Android session and the container, renames the new installation to
# <path>.fresh-SUFFIX (also /var/lib/waydroid-desktop, which the desktop
# installer created, and the new launchers, to
# ~USER/.local/share/waydroid-launchers.fresh-SUFFIX/), moves everything from
# <path>.before-fresh-SUFFIX back and enables and starts the container service.
# Then start Android from the control center as usual.
# fresh-restore.sh [SUFFIX=20261205 [USER=noctis]]
set -eu
suffix=${1:-20261205} user=${2:-noctis}
home=$(getent passwd "$user" | cut -d: -f6)
uid=$(id -u "$user")
system=(/var/lib/waydroid "$home/.local/share/waydroid" /etc/waydroid-extra/images)
state=("$home/.config/Waydroid Desktop" "$home/.local/state/waydroid-desktop")
apps=$home/.local/share/applications
before=$home/.local/share/waydroid-launchers.before-fresh-$suffix
fresh=$home/.local/share/waydroid-launchers.fresh-$suffix
runtime=/usr/share/waydroid-desktop/waydroid-runtime-aosc.deb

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
    [ -e "$path.before-fresh-$suffix" ] || { echo "缺少 $path.before-fresh-$suffix"; exit 1; }
done
for path in "${system[@]}" "${state[@]}" /var/lib/waydroid-desktop; do
    [ ! -e "$path.fresh-$suffix" ] || { echo "$path.fresh-$suffix 已存在"; exit 1; }
done
[ ! -e "$fresh" ] || { echo "$fresh 已存在"; exit 1; }
if ! dpkg-query -W -f='${Status}' waydroid 2>/dev/null | grep -q '^install ok installed$'; then
    [ -e "$runtime" ] || { echo "waydroid 未安装，也没有 $runtime：先安装 waydroid-desktop，再运行本脚本"; exit 1; }
    echo "waydroid 未安装，安装桌面程序自带的适配版"
    apt-get install -y --no-install-recommends --no-upgrade "$runtime"
fi

stop_android
for path in "${system[@]}"; do
    [ ! -e "$path" ] || mv -v -T "$path" "$path.fresh-$suffix"
    mv -v -T "$path.before-fresh-$suffix" "$path"
done
[ ! -e /var/lib/waydroid-desktop ] || mv -v -T /var/lib/waydroid-desktop "/var/lib/waydroid-desktop.fresh-$suffix"
for path in "${state[@]}"; do
    [ ! -e "$path" ] || runuser -u "$user" -- mv -v -T "$path" "$path.fresh-$suffix"
    [ ! -e "$path.before-fresh-$suffix" ] || runuser -u "$user" -- mv -v -T "$path.before-fresh-$suffix" "$path"
done
runuser -u "$user" -- mkdir "$fresh"
if [ -d "$apps" ]; then
    find "$apps" -maxdepth 1 -type f -name 'waydroid.*.desktop' -print0 |
        runuser -u "$user" -- xargs -0 -r mv -t "$fresh"
fi
if [ -d "$before" ]; then
    runuser -u "$user" -- mkdir -p "$apps"
    find "$before" -maxdepth 1 -type f -name 'waydroid.*.desktop' -print0 |
        runuser -u "$user" -- xargs -0 -r mv -t "$apps"
    runuser -u "$user" -- rmdir "$before"
fi
systemctl enable --now waydroid-container.service
waydroid status | head -2
echo "已恢复。新安装保留为 *.fresh-$suffix。请以 $user 身份从控制中心启动 Android。"
