#!/bin/bash
# In the VM as root: after the control center restart the Android session
# stopped. Is the nested Weston still there, and what do the logs say?
set -u
ps -eo pid,etime,args | grep -E "[w]eston|[w]aydroid" | cut -c1-110
echo "--- waydroid.log tail"
grep -v -E "lxc-info|^\([0-9]+\) \[[^]]*\] (RUNNING|FROZEN|STOPPED)$" /var/lib/waydroid/waydroid.log | tail -15
echo "--- session.log tail"
tail -25 /home/tester/.local/state/waydroid-desktop/session.log
