#!/bin/bash
# In the VM as root: replace the installed Waydroid image pair with the
# rebuilt v0.3.0 pair from DIR ($1: system.img.zst, vendor.img.zst and
# SHA256SUMS-images), keeping /var/lib/waydroid/data. Stops the desktop
# user's Android session first (as that user), never deletes user data.
# t10-images.sh DIR [USER]
set -eu
dir=$1 user=${2:-tester}
images=/etc/waydroid-extra/images
uid=$(id -u "$user")
if [ "$(waydroid status | awk '/^Session:/ {print $2}')" = RUNNING ]; then
    su - "$user" -c "XDG_RUNTIME_DIR=/run/user/$uid DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus TERM=dumb waydroid session stop" 2>&1 | grep -v tput || true
fi
for _ in $(seq 30); do
    [ "$(waydroid status | awk '/^Session:/ {print $2}')" != RUNNING ] && break
    sleep 1
done
waydroid status | head -2
[ "$(waydroid status | awk '/^Session:/ {print $2}')" = RUNNING ] && { echo "session still running"; exit 1; }
for image in system vendor; do
    zstd -dq -c "$dir/$image.img.zst" > "$images/$image.img.new"
done
expected() { awk -v n="$1" '$2 ~ "/"n"$" || $2 == n {print $1}' "$dir/SHA256SUMS-images"; }
for image in system vendor; do
    actual=$(sha256sum < "$images/$image.img.new" | cut -d' ' -f1)
    [ "$actual" = "$(expected $image.img)" ] || { echo "$image.img hash mismatch"; rm -f "$images"/*.new; exit 1; }
done
for image in system vendor; do
    mv "$images/$image.img.new" "$images/$image.img"
done
sha256sum "$images/system.img" "$images/vendor.img"
