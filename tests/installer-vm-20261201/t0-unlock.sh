#!/bin/bash
# In the VM as root: unlock the desktop user's graphical session (no
# password typed into the locker) and turn off its automatic screen lock,
# so that long tests are not interrupted. Test VMs only.
set -u
user=${1:-tester}
for s in $(loginctl list-sessions --no-legend | awk -v u="$user" '$3 == u {print $1}'); do
    [ "$(loginctl show-session "$s" -p Type --value)" = tty ] && continue
    loginctl unlock-session "$s" && echo "unlocked session $s ($(loginctl show-session "$s" -p Type --value))"
done
su - "$user" -c "kwriteconfig6 --file kscreenlockerrc --group Daemon --key Autolock false &&
    kwriteconfig6 --file kscreenlockerrc --group Daemon --key LockOnResume false"
su - "$user" -c "kreadconfig6 --file kscreenlockerrc --group Daemon --key Autolock" | sed 's/^/Autolock=/'
