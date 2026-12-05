#!/bin/bash
# In the VM as root: whether Android's setup is complete, and the data
# sharing settings chosen in the setup wizard.
set -u
s() { waydroid shell -- "$@" 2>/dev/null | tr -d '\r'; }
echo "device_provisioned=$(s settings get global device_provisioned)"
echo "user_setup_complete=$(s settings get secure user_setup_complete)"
echo "location_mode=$(s settings get secure location_mode)"
echo "lineage stats_collection: $(s content query --uri content://lineagesettings/secure --projection name:value --where "name='stats_collection'")"
s dumpsys activity activities | grep -m1 topResumedActivity
