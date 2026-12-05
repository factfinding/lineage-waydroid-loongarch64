#!/bin/bash
# In the test VM as root: who changed device_provisioned and
# user_setup_complete (SettingsProvider history), and the Lineage setup
# wizard process and component states.
set -u
a() { timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "$*"; }
a "dumpsys settings" | grep -E "device_provisioned|user_setup_complete" | cut -c1-260 | head -20
echo "== processes"
a "ps -A -o PID,USER,STIME,NAME" | grep -i setupwizard
echo "== lineage setupwizard components"
a "dumpsys package org.lineageos.setupwizard" | grep -A12 -E "disabledComponents|enabledComponents" | head -30
