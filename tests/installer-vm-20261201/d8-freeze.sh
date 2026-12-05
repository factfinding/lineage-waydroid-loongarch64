#!/bin/bash
# On the dev box: in the Debian test VM with Android running, freezes the
# container by hand (waydroid container freeze) for HOLD seconds, thaws it and
# reads the system buffer at once, before it rotates: the Watchdog must log
# "Not running for N ms, not counted" and system_server must keep its pid.
# d8-freeze.sh [HOLD=90]
set -u
hold=${1:-90}
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
a() { g "timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
state() { g 'lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH' 2>/dev/null | tr -d '\r'; }
t() { echo "[$(date +%T)] $*"; }
t "state $(state) system_server=$(a 'pidof system_server')"
g 'waydroid container freeze' 2>&1 | tr -d '\r'
t "state $(state), holding $hold s"
sleep "$hold"
g 'waydroid container unfreeze' 2>&1 | tr -d '\r'
t "state $(state)"
sleep 20
t "system_server=$(a 'pidof system_server')"
a 'logcat -d -b system -v time | grep -E "Watchdog|WATCHDOG" | tail -5'
a 'logcat -d -b events -v time | grep -E "am_anr|watchdog" | tail -5'
a 'ls /data/system/dropbox | grep -E "anr|watchdog"'
t done
