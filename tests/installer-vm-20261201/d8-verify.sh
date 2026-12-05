#!/bin/bash
# On the dev box: in the Debian test VM after d3-fresh.sh with the images
# that ignore frozen time and follow the host's time zone. Starts Android from
# the control center (工作台 at 372,445), records the setup state at
# boot_completed, waits until Android is paused (frozen), keeps it paused for
# HOLD seconds, opens 文件 (110,263 then 551,520), watches system_server for
# WATCH seconds, then keeps 文件 open until Google's setup wizard reaches its
# deferred-notification step (at most SETTLE seconds) plus two minutes, the
# point where it had set America/Los_Angeles. Final checks: dropbox, ANRs,
# the Watchdog's "not counted" lines, time zone state, status bar.
# d8-verify.sh NAME [HOLD [WATCH [SETTLE]]]
set -u
name=$1 hold=${2:-300} watch=${3:-240} settle=${4:-1200}
logs=$HOME/aosp-la64/logs/release-v0.3.0
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
host() { ssh la64-root "cd /data/libvirt/install/aosc-desktop-test && VM_DIR=/data/libvirt/install/debian-loong64-test VM_NAME=debian-loong64-test $*"; }
shot() { host "bash vm.sh screenshot /data/libvirt/install/debian-loong64-test/$1.png" > /dev/null 2>&1
    scp -q "la64-root:/data/libvirt/install/debian-loong64-test/$1.png" "$logs/debian-$1.png"; }
click() { host "CLICK_WAIT=${3:-2} bash click.sh $1 $2 /data/libvirt/install/debian-loong64-test/$name-click.png" > /dev/null 2>&1; }
state() { g 'lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH' 2>/dev/null | tr -d '\r'; }
a() { g "timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
suw=/home/noctis/.local/share/waydroid/data/user_de/0/com.google.android.setupwizard/shared_prefs/SetupWizardPrefs.xml
lifecycle() { g "grep -o 'lifecycleStatusHistory\">[^<]*' $suw 2>/dev/null" | tr -d '\r' | sed 's/&#10;/\n  /g; s/&quot;/"/g'; }
tz() { a 'echo tz=$(getprop persist.sys.timezone) host_tz=$(getprop persist.waydroid.host_timezone) date=$(date +%H:%M:%S%z)'; }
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
a 'echo system_server=$(pidof system_server) provisioned_prop=$(getprop persist.sys.device_provisioned) global=$(settings get global device_provisioned) secure=$(settings get secure user_setup_complete); dumpsys statusbar | grep -E "mDisabled1"; dumpsys activity activities | grep -m1 topResumedActivity'
tz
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
shot "$name-open"
end=$(($(date +%s) + settle))
while [ "$(date +%s)" -lt "$end" ]; do
    lifecycle | grep -q '"deferred-notification" start' && break
    sleep 30
done
t "setup wizard lifecycle:"
lifecycle
sleep 120
t "final ($(state))"
a 'echo system_server=$(pidof system_server); ls /data/system/dropbox | grep -E "watchdog|anr|crash"; dumpsys statusbar | grep -E "mDisabled1"; dumpsys activity activities | grep -m1 topResumedActivity'
tz
a 'dumpsys time_zone_detector | grep -A3 "Manual suggestion history"'
a 'logcat -d -b all -v time | grep -E "WaydroidHostTimeZone|Watchdog: Not running|am_anr|WATCHDOG KILLING"'
shot "$name-end"
