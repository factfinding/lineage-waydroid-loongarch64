#!/bin/bash
# In the VM as root: why does the container stay frozen? Prints the
# Waydroid log's freeze/unfreeze lines, the session state, and (after
# unfreezing) Android's power state and screen-off timeout.
set -u
echo "--- waydroid.log"
grep -n -i -E "freez|suspend|show-full-ui|unfreez|Starting|Stopping|launch" /var/lib/waydroid/waydroid.log | tail -25
echo "--- status"
waydroid status 2>&1
echo "--- session log tail"
tail -15 /home/tester/.local/state/waydroid-desktop/session.log 2>/dev/null
