#!/bin/bash
# In the VM as root: kernel, page size, graphical sessions and whether the
# desktop package is installed.
echo "kernel $(uname -r), page size $(getconf PAGESIZE)"
loginctl list-sessions --no-legend
for s in $(loginctl list-sessions --no-legend | awk '{print $1}'); do
    loginctl show-session "$s" -p Type -p Desktop -p Name -p State
done
dpkg-query -W -f '${Package} ${Version}\n' waydroid-desktop waydroid 2>&1
