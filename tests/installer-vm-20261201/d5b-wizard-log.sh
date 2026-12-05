#!/bin/bash
# In the test VM as root: log lines of the current boot (after the given
# time, default 13:25:00) about the two setup wizards and provisioning.
set -u
since=${1:-"12-05 13:25:00"}
timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "logcat -d -b all" |
    awk -v s="$since" "substr(\$0,1,14) >= s" |
    grep -i -E "lineageos.setupwizard|SetupWizard[A-Za-z]*:|device_provisioned|user_setup_complete|StatusBarManager|disable2?\(|am_kill.*setupwizard|force-?stop.*setupwizard|pkg_disable|setComponentEnabled" |
    grep -v -E "auditd|StorageManagerService|sysui_multi_action" | cut -c1-230 | head -${2:-80}
