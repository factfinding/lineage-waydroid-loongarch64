#!/bin/bash
# Quiet the device before benchmarks (2026-11-11 handoff, section 6) or
# restore background AOT afterwards. Runs on the dev box.
# Usage: quiet.sh on|off
set -eu
L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
case "${1:-}" in
on)
    ssh la64-root "
$L /system/bin/setprop ctl.stop berberis_aot
for p in \$($L /system/bin/pm list packages -3 | sed 's/^package://'); do
    $L /system/bin/am force-stop \$p
done
# Play Store background updates are a system app and can keep more than one
# core busy for a long time; they restart on demand.
$L /system/bin/am force-stop com.android.vending
$L /system/bin/am kill-all
sleep 20
echo berberis_aot=\$($L /system/bin/getprop init.svc.berberis_aot)
cat /proc/loadavg
ps -eo pid,comm,pcpu --sort=-pcpu | head -6
"
    ;;
off)
    ssh la64-root "$L /system/bin/setprop ctl.start berberis_aot
echo berberis_aot=\$($L /system/bin/getprop init.svc.berberis_aot)"
    ;;
*)
    echo "usage: $0 on|off" >&2
    exit 2
    ;;
esac
