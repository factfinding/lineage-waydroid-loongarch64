#!/bin/bash
# In the VM as root: Android-side records (Android time = UTC+8) from the
# end of the setup wizard to the 12:09:31 UTC freeze: window, HWC, power,
# provisioning and activity lines between 20:00 and 20:10.
set -u
waydroid shell -- logcat -d -v time -b all 2>/dev/null > /root/t8-logcat.txt
echo "lines $(wc -l < /root/t8-logcat.txt), first $(grep -m1 -E '^[0-9]{2}-' /root/t8-logcat.txt | cut -c1-18)"
grep -E "^12-04 20:0[0-9]" /root/t8-logcat.txt |
    grep -i -E "hwc|wayland|close|active_apps|PowerManager|sleep|wakefulness|provision|setupwizard|ActivityTaskManager: (START|Displayed)|launcher" |
    grep -v -E "host-AIDL|BackendUnified|Finsky" | cut -c1-200 | tail -40
