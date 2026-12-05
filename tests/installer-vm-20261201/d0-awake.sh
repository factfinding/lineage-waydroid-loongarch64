#!/bin/bash
# In a test VM as root (test VMs only), for a Plasma Wayland session: keep
# the display on and the session unlocked while tests run. Plasma power
# management neither dims nor turns off the display when idle, and the
# screen locker does not lock on idle. Then reload both.
set -u
user=${1:-noctis}
uid=$(id -u "$user")
su - "$user" -c "export XDG_RUNTIME_DIR=/run/user/$uid DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus TERM=dumb
    for g in AC Battery LowBattery; do
        kwriteconfig6 --file powermanagementprofilesrc --group \$g --group Display --key TurnOffDisplayWhenIdle false
        kwriteconfig6 --file powermanagementprofilesrc --group \$g --group Display --key DimDisplayWhenIdle false
    done
    kwriteconfig6 --file kscreenlockerrc --group Daemon --key Autolock false
    kwriteconfig6 --file kscreenlockerrc --group Daemon --key LockOnResume false
    dbus-send --session --type=method_call --dest=org.kde.Solid.PowerManagement /org/kde/Solid/PowerManagement org.kde.Solid.PowerManagement.reparseConfiguration
    dbus-send --session --type=method_call --dest=org.kde.Solid.PowerManagement /org/kde/Solid/PowerManagement org.kde.Solid.PowerManagement.refreshStatus
    dbus-send --session --type=method_call --dest=org.freedesktop.ScreenSaver /ScreenSaver org.kde.screensaver.configure
    kreadconfig6 --file kscreenlockerrc --group Daemon --key Autolock" 2>&1 | grep -v tput
