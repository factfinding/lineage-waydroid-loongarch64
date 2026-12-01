#!/bin/bash
# Deploys org.lineageos.platform.jar of lineage-sdk a1d6cd0c (per-app host
# window sizes, persist.waydroid.window_size.<package>) into the system overlay
# and installs waydroid-desktop 0.9.0 (5366a45: no tab workspace, apps open as
# desktop windows, window size setting) with apt-get, never the desktop
# installer's `install` operation. $1 = expected sha256 prefix of the jar,
# $2 of the deb. Then checks the bounds Android gives the calculator for a
# ratio and for a size, and restores its property. Runs on the dev box
# (user-approved 2026-12-01: "可以").
cd ~/aosp-la64
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
L=logs/window-size-20261201
JAR=$L/org.lineageos.platform.jar
DEB=waydroid-desktop/dist/waydroid-desktop_0.9.0_aosc_loongarch64.deb
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/framework/org.lineageos.platform.jar $JAR
jar=$(sha256sum $JAR | cut -c1-64)
deb=$(sha256sum $DEB | cut -c1-64)
echo "jar $jar"
echo "deb $deb"
case $jar in $1*) ;; *) echo "unexpected jar (want $1)"; exit 1 ;; esac
case $deb in $2*) ;; *) echo "unexpected deb (want $2)"; exit 1 ;; esac
scp -q -o ServerAliveInterval=15 $JAR la64-root:/home/noctis/org.lineageos.platform-candidate.jar
scp -q -o ServerAliveInterval=15 $DEB la64-root:/root/waydroid-desktop_0.9.0_aosc_loongarch64.deb
[ "$($SSH la64-root "sha256sum /home/noctis/org.lineageos.platform-candidate.jar" | cut -c1-64)" = "$jar" ] ||
    { echo "jar transfer mismatch"; exit 1; }
[ "$($SSH la64-root "sha256sum /root/waydroid-desktop_0.9.0_aosc_loongarch64.deb" | cut -c1-64)" = "$deb" ] ||
    { echo "deb transfer mismatch"; exit 1; }
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
echo "container jar before: $($SSH la64-root "$LXC /system/bin/sha256sum /system/framework/org.lineageos.platform.jar" | cut -c1-16)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s $jar" <<'EOF'
set -eu
stage=/home/noctis/org.lineageos.platform-candidate.jar
dst=/var/lib/waydroid/overlay_rw/system/system/framework/org.lineageos.platform.jar
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-window-size
test "$(sha256sum "$stage" | cut -d ' ' -f 1)" = "$1"
mkdir -p "$backup"
cp -a "$dst" "$backup/org.lineageos.platform.jar.overlay-before"
install -o root -g root -m 0644 "$stage" "$dst"
echo "DEPLOY_BACKUP=$backup"
sha256sum "$backup/org.lineageos.platform.jar.overlay-before" "$dst"
EOF
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 72); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
echo "container jar: $($SSH la64-root "$LXC /system/bin/sha256sum /system/framework/org.lineageos.platform.jar" | cut -c1-16)"
echo "library: $($SSH la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-16)"
echo "waydroid.window_size_per_app=[$($SSH la64-root "$LXC /system/bin/getprop waydroid.window_size_per_app")]"
echo "multi_windows=[$($SSH la64-root "$LXC /system/bin/getprop persist.waydroid.multi_windows")] display=$($SSH la64-root "$LXC /system/bin/wm size" | tail -1)"

echo "== desktop"
echo "installed before: $($SSH la64-root "dpkg-query -W -f '\${Version}' waydroid-desktop")"
$SSH la64-root "DEBIAN_FRONTEND=noninteractive apt-get install -y /root/waydroid-desktop_0.9.0_aosc_loongarch64.deb 2>&1 | tail -4"
echo "installed after: $($SSH la64-root "dpkg-query -W -f '\${Version}' waydroid-desktop")"
$SSH la64-root "ls /usr/lib/waydroid-desktop/waydroid_desktop/display.py 2>&1 | tail -1; grep -c window_size /usr/lib/waydroid-desktop/waydroid_desktop/app_props.py"

echo "== window bounds (com.android.calculator2)"
P=persist.waydroid.window_size.com.android.calculator2
bounds() {
    sleep 6
    $SSH la64-root "$LXC /system/bin/dumpsys activity activities" |
        grep -A40 "A=[0-9]*:com.android.calculator2" | grep -m2 -o -E "(mBounds|bounds)=Rect\([^)]*\)"
}
for value in 9:20 1280x720; do
    $SSH la64-device "waydroid prop set $P $value"
    echo "$P=[$($SSH la64-root "$LXC /system/bin/getprop $P")]"
    $SSH la64-device "env $SESSION_ENV waydroid app launch com.android.calculator2"
    echo "launched with $value:"
    bounds
    $SSH la64-root "$LXC /system/bin/am force-stop com.android.calculator2"
    sleep 2
done
$SSH la64-device "waydroid prop set $P ''"
echo "$P restored: [$($SSH la64-root "$LXC /system/bin/getprop $P")]"
$SSH la64-root "$LXC /system/bin/logcat -d -s WayDroidService:W | tail -5"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
