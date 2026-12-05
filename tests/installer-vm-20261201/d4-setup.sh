#!/bin/bash
# In the test VM as root, after the first boot of an install with the setup
# wizard skipped (ro.setupwizard.mode=DISABLED): the provisioning state, the
# locale and time zone from the first-boot properties, the resumed
# activity, the setup wizard packages, the status bar disable flags and any
# setup notification.
set -u
a() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "$*"; }
s=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)
echo "container $s"
[ "$s" = RUNNING ] || exit 1
for p in sys.boot_completed ro.setupwizard.mode persist.sys.device_provisioned persist.sys.locale \
    persist.sys.timezone ro.product.locale; do
    echo "$p=$(a getprop $p)"
done
echo "global device_provisioned=$(a settings get global device_provisioned)"
echo "secure user_setup_complete=$(a settings get secure user_setup_complete)"
echo "secure tv_user_setup_complete=$(a settings get secure tv_user_setup_complete)"
echo "== config"
a am get-config | grep -E '^config:' | tr ' ' '\n' | grep -E '^[a-z]{2}(-r[A-Z]{2})?'
echo "== time"
a date
echo "== resumed"
a dumpsys activity activities | grep -E 'topResumedActivity|ResumedActivity:' | head -3
echo "== setup packages (enabled state)"
for pkg in com.google.android.setupwizard org.lineageos.setupwizard; do
    echo "$pkg: $(a pm list packages -d | grep -c "^package:$pkg\$") disabled, $(a pm list packages -e | grep -c "^package:$pkg\$") enabled"
done
echo "== status bar"
a dumpsys statusbar | grep -iE 'disable' | head -6
echo "== notifications"
a dumpsys notification --noredact | grep -E '^ +NotificationRecord' | sed 's/^ *//' | cut -c1-160
