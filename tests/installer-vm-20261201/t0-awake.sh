#!/bin/bash
# In the VM as root: keep the test desktop's display on (test VMs only):
# X11 DPMS and screen saver off, and Plasma's power management neither
# dims nor turns off the display when idle.
set -u
user=${1:-tester}
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS)=' | tr '\n' ' ')
su - "$user" -c "env $envs TERM=dumb sh -c '
    xset -dpms; xset s off; xset dpms force on
    for g in AC Battery LowBattery; do
        kwriteconfig6 --file powermanagementprofilesrc --group \$g --group Display --key TurnOffDisplayWhenIdle false
        kwriteconfig6 --file powermanagementprofilesrc --group \$g --group Display --key DimDisplayWhenIdle false
    done
    xset q | grep -A2 -E \"DPMS|Screen Saver\" | tr -s \" \" | head -6'" 2>&1 | grep -v tput
