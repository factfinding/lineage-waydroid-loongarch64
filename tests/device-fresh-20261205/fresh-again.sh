#!/bin/bash
# On the device as root, after a new install made on top of fresh-aside.sh:
# put that install aside as <path>.fresh-TAG (nothing deleted) and remove what
# the desktop and its installer added, so that the desktop can install from
# scratch again. The original installation stays in <path>.before-fresh-SUFFIX
# for fresh-restore.sh.
# Removes waydroid-desktop, waydroid and the packages the installer added that
# the device did not have (PACKAGES, default "weston gbinder-python pyclip"),
# their automatic dependencies, the configuration they leave and the Python
# bytecode caches left under /usr/lib/waydroid and /usr/lib/waydroid-desktop.
# fresh-again.sh TAG [USER=noctis]
set -eu
tag=$1 user=${2:-noctis}
packages=${PACKAGES:-weston gbinder-python pyclip}
home=$(getent passwd "$user" | cut -d: -f6)
uid=$(id -u "$user")
system=(/var/lib/waydroid "$home/.local/share/waydroid" /etc/waydroid-extra/images /var/lib/waydroid-desktop)
state=("$home/.config/Waydroid Desktop" "$home/.local/state/waydroid-desktop")
apps=$home/.local/share/applications
launchers=$home/.local/share/waydroid-launchers.fresh-$tag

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

for path in "${system[@]}" "${state[@]}"; do
    [ ! -e "$path.fresh-$tag" ] || { echo "$path.fresh-$tag 已存在"; exit 1; }
done
[ ! -e "$launchers" ] || { echo "$launchers 已存在"; exit 1; }

stop_android
if systemctl is-enabled -q waydroid-container.service 2>/dev/null; then
    systemctl disable waydroid-container.service
fi
for path in "${system[@]}"; do
    [ ! -e "$path" ] || mv -v -T "$path" "$path.fresh-$tag"
done
for path in "${state[@]}"; do
    [ ! -e "$path" ] || runuser -u "$user" -- mv -v -T "$path" "$path.fresh-$tag"
done
runuser -u "$user" -- mkdir "$launchers"
if [ -d "$apps" ]; then
    find "$apps" -maxdepth 1 -type f -name 'waydroid.*.desktop' -print0 |
        runuser -u "$user" -- xargs -0 -r mv -t "$launchers"
fi
echo "已挪开 $(find "$launchers" -type f | wc -l) 个应用启动器到 $launchers"

rc_before=$(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' | sed -n 's/^rc  *//p' | sort)
apt-mark unhold waydroid >/dev/null 2>&1 || true
remove=()
for p in waydroid-desktop waydroid $packages; do
    [ "$(dpkg-query -W -f='${db:Status-Abbrev}' "$p" 2>/dev/null)" = "ii " ] && remove+=("$p")
done
[ ${#remove[@]} -eq 0 ] || apt-get remove -y "${remove[@]}"
apt-get autoremove -y
rc_after=$(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' | sed -n 's/^rc  *//p' | sort)
purge=$(comm -13 <(printf '%s\n' "$rc_before") <(printf '%s\n' "$rc_after") | grep . || true)
[ -z "$purge" ] || dpkg --purge $purge
for dir in /usr/lib/waydroid /usr/lib/waydroid-desktop; do
    [ -d "$dir" ] || continue
    find "$dir" -type d -name __pycache__ -prune -exec rm -rf {} +
    find "$dir" -depth -type d -empty -delete
    [ ! -e "$dir" ] || { echo "$dir 里还剩："; find "$dir" -type f; }
done
echo "完成。新安装保留为 *.fresh-$tag；原来的环境仍可用 fresh-restore.sh 恢复。"
