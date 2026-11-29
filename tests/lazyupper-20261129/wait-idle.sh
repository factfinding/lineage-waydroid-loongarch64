#!/bin/bash
# Runs lazyupper-round.sh once the device has been idle (container RUNNING,
# the launcher in front) for IDLE_MIN consecutive minutes; gives up after
# MAX_MIN. Dev box, from ~/aosp-la64.
cd ~/aosp-la64
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
idle=0
for minute in $(seq 1 ${MAX_MIN:-720}); do
    state=$(ssh la64-root "lxc-info -P /var/lib/waydroid/lxc -n waydroid -s" 2>/dev/null < /dev/null | awk '{print $2}')
    top=""
    [ "$state" = RUNNING ] && top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null < /dev/null | grep -m1 topResumedActivity)
    case "$top" in
    *launcher3*) idle=$((idle + 1)) ;;
    *) idle=0 ;;
    esac
    echo "$(date +%H:%M) state=$state idle=$idle $(echo $top | grep -oE 'u0 [^ ]+')"
    if [ $idle -ge ${IDLE_MIN:-10} ]; then
        ROUND=${ROUND:-r1} bash lineage-waydroid-loongarch64/tests/lazyupper-20261129/lazyupper-round.sh
        exit 0
    fi
    sleep 60
done
echo "gave up waiting"
