#!/bin/bash
# In the VM as root (test VM only): undo t11-nolock (LockSettings
# lockscreen.disabled back to false), so that the next boot shows whether
# the image itself keeps the swipe keyguard away on existing data.
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
[ "$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)" = RUNNING ] || { echo "container not running"; exit 1; }
echo "$(attach /system/bin/cmd lock_settings set-disabled false 2>&1)"
echo "get-disabled: $(attach /system/bin/cmd lock_settings get-disabled 2>&1)"
