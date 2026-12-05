#!/bin/bash
# In the VM (or on a host) as root: the battery state Android reports, the
# health HAL that provides it, and the host power supplies it can see.
set -u
echo "--- dumpsys battery"
waydroid shell -- dumpsys battery 2>/dev/null | tr -d '\r'
echo "--- health HAL"
waydroid shell -- sh -c 'ps -A -o PID,NAME | grep -i health; getprop | grep -i -E "health|battery|charger" | head' 2>/dev/null | tr -d '\r'
waydroid shell -- sh -c 'ls /sys/class/power_supply/ 2>&1; ls /vendor/bin/hw/ | grep -i health; ls /vendor/etc/vintf/manifest/ | grep -i health' 2>/dev/null | tr -d '\r'
echo "--- host power supplies"
ls /sys/class/power_supply/ 2>&1
for p in /sys/class/power_supply/*; do [ -e "$p" ] && echo "$p: type=$(cat $p/type 2>/dev/null) online=$(cat $p/online 2>/dev/null) capacity=$(cat $p/capacity 2>/dev/null)"; done
