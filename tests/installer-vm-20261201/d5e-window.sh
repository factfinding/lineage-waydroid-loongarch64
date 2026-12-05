#!/bin/bash
# In the test VM as root: warning and error log lines between FROM and TO,
# with the init and system_server lines of any level.
set -u
from=$1 to=$2
timeout -s KILL 40 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "logcat -d -b all -v threadtime" |
    awk -v f="$from" -v t="$to" "substr(\$0,1,14) >= f && substr(\$0,1,14) <= t" |
    awk "\$5 ~ /^[EFW]\$/ || / init / || \$3 == 454 && \$5 ~ /^[IEFW]\$/" |
    grep -v -E "Slow (dispatch|delivery|operation)|auditd|lowmemorykiller|killinfo" | cut -c1-230
