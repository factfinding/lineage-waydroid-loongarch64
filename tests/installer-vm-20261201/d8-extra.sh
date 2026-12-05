#!/bin/bash
# On the dev box, after d8-verify.sh: saves the full logcat of the Debian test
# VM's Android, the Watchdog lines (brief format "Watchdog(pid): ..."), ANR
# events and the headers of the crash entries in dropbox.
# d8-extra.sh NAME
set -u
name=$1
logs=$HOME/aosp-la64/logs/release-v0.3.0
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
a() { g "timeout -s KILL 60 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
a 'logcat -d -b all -v time' > "$logs/debian-$name-logcat.txt"
echo "logcat lines: $(wc -l < "$logs/debian-$name-logcat.txt")"
echo "== Watchdog"
grep -E "Watchdog|WATCHDOG" "$logs/debian-$name-logcat.txt" | grep -vE "^\S+ \S+ D/" | head -40
echo "== ANR / crash events"
grep -E "am_anr|am_crash|ANR in|FATAL EXCEPTION|am_proc_died.*system" "$logs/debian-$name-logcat.txt" | head -40
echo "== dropbox"
a 'ls -l /data/system/dropbox'
for f in $(a 'ls /data/system/dropbox' | grep -E "crash|anr|watchdog"); do
    echo "== $f"
    case $f in
        *.gz) a "zcat /data/system/dropbox/$f | head -30" ;;
        *) a "head -30 /data/system/dropbox/$f" ;;
    esac
done
