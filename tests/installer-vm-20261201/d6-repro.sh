#!/bin/bash
# On the dev box: in the Debian test VM after d3-fresh.sh, start Android from
# the control center (工作台 at 372,445), record the setup state right after
# boot_completed, wait until Android is paused (frozen), keep it paused for
# HOLD seconds, open 文件 from the app center (110,263 then 551,520) and
# watch system_server for WATCH seconds: a Watchdog restart shows as a new
# system_server pid and a system_server_watchdog dropbox entry.
# d6-repro.sh NAME [HOLD [WATCH]]
set -u
name=$1 hold=${2:-180} watch=${3:-240}
here=$(cd "$(dirname "$0")" && pwd)
logs=$HOME/aosp-la64/logs/release-v0.3.0
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
host() { ssh la64-root "cd /data/libvirt/install/aosc-desktop-test && VM_DIR=/data/libvirt/install/debian-loong64-test VM_NAME=debian-loong64-test $*"; }
shot() { host "bash vm.sh screenshot /data/libvirt/install/debian-loong64-test/$1.png" > /dev/null 2>&1
    scp -q "la64-root:/data/libvirt/install/debian-loong64-test/$1.png" "$logs/debian-$1.png"; }
click() { host "CLICK_WAIT=${3:-2} bash click.sh $1 $2 /data/libvirt/install/debian-loong64-test/$name-click.png" > /dev/null 2>&1; }
state() { g 'lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH' 2>/dev/null | tr -d '\r'; }
a() { g "timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
start=$(date +%s)
t() { echo "[$(date +%T) +$(($(date +%s) - start))s] $*"; }
click 372 445
b=""
while [ $(($(date +%s) - start)) -lt 900 ]; do
    sleep 15
    [ "$(state)" = RUNNING ] && b=$(a getprop sys.boot_completed)
    [ "$b" = 1 ] && break
done
t "boot_completed=$b"
a 'echo system_server=$(pidof system_server) provisioned_prop=$(getprop persist.sys.device_provisioned) global=$(settings get global device_provisioned) secure=$(settings get secure user_setup_complete); dumpsys statusbar | grep -E "mDisabled1|pkg="; dumpsys activity activities | grep -m1 topResumedActivity'
first=$(a pidof system_server)
shot "$name-boot"
while [ $(($(date +%s) - start)) -lt 1800 ]; do
    [ "$(state)" = FROZEN ] && break
    sleep 10
done
t "container $(state)"
sleep "$hold"
t "open 文件 after $hold s paused"
click 110 263 4
click 551 520 2
end=$(($(date +%s) + watch))
while [ "$(date +%s)" -lt "$end" ]; do
    sleep 20
    s=$(state)
    p=$([ "$s" = RUNNING ] && a pidof system_server)
    t "container $s system_server=${p:-?}"
    [ -n "$p" ] && [ "$p" != "$first" ] && t "system_server restarted ($first -> $p)" && break
done
shot "$name-end"
a 'ls /data/system/dropbox | grep -E "watchdog|anr|crash"; dumpsys statusbar | grep -E "mDisabled1|pkg="; getprop persist.sys.device_provisioned; dumpsys activity activities | grep -m1 topResumedActivity; dumpsys package org.lineageos.setupwizard | grep -A2 disabledComponents'
