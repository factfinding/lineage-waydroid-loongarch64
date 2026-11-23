#!/bin/bash
# Deploys the mouse-only touch compatibility framework.jar (frameworks/base
# ViewRootImpl) into the system overlay, like the 2026-09-19 per-app touch
# deploy. $1 = expected sha256 prefix of the candidate. Stops the session as
# noctis, installs the jar as root with a backup record, restarts, then checks
# boot, the container's jar and the probe: gamepad motion must keep its source,
# an injected mouse tap must still arrive as touch input. Runs on the dev box
# (user-approved 2026-11-23: "修吧").
cd ~/aosp-la64
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
L=logs/touch-click-20261123
JAR=$L/out/framework-fix.jar
want=$(sha256sum $JAR | cut -c1-64)
echo "candidate $want"
case $want in $1*) ;; *) echo "unexpected candidate (want $1)"; exit 1 ;; esac
scp -q -o ServerAliveInterval=15 $JAR la64-root:/home/noctis/framework-candidate.jar
have=$($SSH la64-root "sha256sum /home/noctis/framework-candidate.jar" | cut -c1-64)
[ "$have" = "$want" ] || { echo "transfer mismatch: $have"; exit 1; }
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
echo "container jar before: $($SSH la64-root "$LXC /system/bin/sha256sum /system/framework/framework.jar" | cut -c1-16)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s $want" <<'EOF'
set -eu
stage=/home/noctis/framework-candidate.jar
dst=/var/lib/waydroid/overlay_rw/system/system/framework/framework.jar
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-touch-mouse-only
test "$(sha256sum "$stage" | cut -d ' ' -f 1)" = "$1"
mkdir -p "$backup"
if [ -e "$dst" ]; then
    cp -a "$dst" "$backup/framework.jar.overlay-before"
else
    echo "No overlay framework.jar before this deploy; the system image's" > "$backup/README"
    echo "framework.jar (39fa5c78...) was in use. Roll back by removing $dst." >> "$backup/README"
fi
install -o root -g root -m 0644 "$stage" "$dst"
echo "DEPLOY_BACKUP=$backup"
sha256sum "$dst"
EOF
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 72); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
echo "container jar: $($SSH la64-root "$LXC /system/bin/sha256sum /system/framework/framework.jar" | cut -c1-16)"
echo "library: $($SSH la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-16)"
echo "touch compat for the probe: [$($SSH la64-root "$LXC /system/bin/getprop persist.waydroid.fake_touch.org.waydroid.touchcompatprobe")]"
sleep 15
$SSH la64-root "$LXC /system/bin/logcat -c -b main; $LXC /system/bin/am start -W -n org.waydroid.touchcompatprobe/.MainActivity | tail -1"
sleep 3
$SSH la64-root "$LXC /system/bin/input mouse tap 600 400"
sleep 8
$SSH la64-root "$LXC /system/bin/logcat -d -s TouchCompatProbe:I" > $L/probe-after-fix.txt
echo "probe events: $(grep -c TouchCompatProbe: $L/probe-after-fix.txt)"
sed 's/^.*TouchCompatProbe: //' $L/probe-after-fix.txt | grep -o '^[a-z]* ACTION_[A-Z_]* src=0x[0-9a-f]*.*dev=[0-9]*' |
    sed 's/ tool=.*dev=/ dev=/' | sort | uniq -c
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
