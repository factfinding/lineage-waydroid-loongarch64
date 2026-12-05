#!/bin/bash
# In the VM as root: why does Android show its keyguard? Lock settings,
# credential type and the setup state.
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
echo "get-disabled: $(attach /system/bin/cmd lock_settings get-disabled)"
attach /system/bin/cmd lock_settings get-disabled --user 0 2>&1 | head -2
attach /system/bin/dumpsys lock_settings 2>/dev/null | grep -i -E "disabled|CredentialType|quality|isSecure|lockscreen" | head -10
for k in secure:user_setup_complete global:device_provisioned secure:lockscreen.disabled; do
    echo "$k=$(attach /system/bin/settings get ${k%%:*} ${k#*:})"
done
attach /system/bin/logcat -d -v time -b all | grep -i -E "setLockScreenDisabled|lockscreen.disabled|KeyguardViewMediator.*(doKeyguard|showLocked|onSystemReady)" | tail -10 | cut -c1-200
