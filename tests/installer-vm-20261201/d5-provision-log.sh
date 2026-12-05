#!/bin/bash
# In the test VM as root: the provisioning properties and the boot log lines
# about provisioning, the setup wizards and status bar disables.
set -u
a() { timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "$*"; }
a 'getprop | grep -i provision'
echo ---
a 'logcat -d -b all' | grep -i -E 'provision|SetupWizard|setupwizard|disable\(|avc.*device_prov|property_service.*device_prov|Unable to set property' |
    grep -v -E 'pkg=com\.google\.android\.setupwizard.*(Skipping|skip)' | cut -c1-240 | head -80
