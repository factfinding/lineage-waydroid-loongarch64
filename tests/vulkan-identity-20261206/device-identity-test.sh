#!/bin/bash
# On the device as root: put the Mesa libraries with the per-app Vulkan GPU
# identity and the Genshin copy barrier into the vendor overlay, restart
# Android as noctis, and check them with probes named like packages.
# Inputs in /root/vulkan-identity-20261206/: libgallium_dri.so,
# vulkan.radeon.so, drirc (00-mesa-defaults.conf), identity-probe (Vulkan),
# gl-probe (GL, --as NAME).
# Rollback: stop the session as noctis, remove lib64/libgallium_dri.so,
# lib64/hw/vulkan.radeon.so and etc/drirc from /var/lib/waydroid/overlay/vendor/
# (the overlay was empty before), start the session again.
set -eu
IN=/root/vulkan-identity-20261206
P=/var/lib/waydroid/lxc
OV=/var/lib/waydroid/overlay/vendor/lib64
R=/data/local/tmp/vulkan-identity-20261206
KEY=persist.waydroid.gpu_identity.
APP=com.test.gpuidentity
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
state() { lxc-info -P $P -n waydroid -sH 2>/dev/null || echo STOPPED; }

if [ "${1:-}" != --no-deploy ]; then
    bk=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-mesa-identity
    mkdir -p "$bk"
    find /var/lib/waydroid/overlay/vendor -type f > "$bk/overlay-vendor-files-before.txt"
    echo "vendor overlay files before: $(wc -l < "$bk/overlay-vendor-files-before.txt")" > "$bk/README"
    cp -p $IN/libgallium_dri.so $IN/vulkan.radeon.so $IN/drirc "$bk/"
    echo "backup: $bk"
    sha256sum $IN/libgallium_dri.so $IN/vulkan.radeon.so $IN/drirc

    echo "== stop Android ($(state))"
    [ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
    u waydroid session stop || true
    for _ in $(seq 60); do
        s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
    done
    echo "container: $(state)"
    install -D -m 644 -o root -g root $IN/libgallium_dri.so $OV/libgallium_dri.so
    install -D -m 644 -o root -g root $IN/vulkan.radeon.so $OV/hw/vulkan.radeon.so
    install -D -m 644 -o root -g root $IN/drirc /var/lib/waydroid/overlay/vendor/etc/drirc

    echo "== start Android as noctis"
    u setsid -f waydroid session start > /root/mesa-identity-session.log 2>&1 < /dev/null
    for i in $(seq 180); do
        [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
        sleep 1
    done
    echo "boot_completed after ${i} s"
fi
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
a sha256sum /vendor/lib64/libgallium_dri.so /vendor/lib64/hw/vulkan.radeon.so /vendor/etc/drirc

# Android's /data is the user's Waydroid data directory: copy through lxc-attach.
a mkdir -p $R
a sh -c "cat > $R/$APP && chmod 755 $R/$APP" < $IN/identity-probe
for name in $APP:worker $APP.other com.miHoYo.ys.bilibili com.miHoYo.Yuanshen; do
    a ln -f $R/$APP "$R/$name"
done
a sh -c "cat > $R/gl-probe && chmod 755 $R/gl-probe" < $IN/gl-probe
a sha256sum $R/$APP $R/gl-probe
before=$(a getprop $KEY$APP)

vk() {  # vk CASE VALUE NAME: set the property of $APP, run the probe as NAME
    a setprop $KEY$APP "$2"
    [ "$(a getprop $KEY$APP)" = "$2" ] || { echo "setprop failed: $2"; exit 1; }
    printf '%s\t%s\t%s\t' "$1" "$2" "$3"
    a "$R/$3" || echo "exit $?"
}
mark=$(a date '+%m-%d %H:%M:%S.000')
echo "== Vulkan (case, value, process, result)"
vk default "" $APP
vk native native $APP
vk mali-g710 mali-g710 $APP
vk mali-g77 mali-g77 $APP
vk adreno-750 adreno-750 $APP
vk custom-arm "custom:ARM|Mali-G710" $APP
vk custom-other "custom:Example Vendor|GPU <Example> (TM)" $APP
vk invalid "custom:ARM|" $APP
vk child mali-g710 $APP:worker
vk different-app mali-g710 $APP.other
echo "== Genshin process names (their own properties, unchanged)"
for g in com.miHoYo.ys.bilibili com.miHoYo.Yuanshen; do
    printf '%s\t%s\t' "$g" "$(a getprop $KEY$g)"
    a "$R/$g" || echo "exit $?"
done
echo "== GL"
for v in mali-g710 "custom:ARM|Mali-G710" native; do
    a setprop $KEY$APP "$v"
    printf '%s\t' "$v"
    a $R/gl-probe --as $APP | grep -E '^(VENDOR|RENDERER|PROCESS) ' | tr '\n' '\t'
    echo
done
a setprop $KEY$APP "$before"
echo "restored $KEY$APP='$(a getprop $KEY$APP)'"
echo "== Mesa log"
a logcat -d -v time -T "$mark" | grep -E 'radv: ' | sed -E 's/^[0-9-]+ [0-9:.]+ //' | sort | uniq -c | cut -c1-230
echo "crash buffer since start:"; a logcat -d -b crash -v time -T "$mark" | tail -5 | cut -c1-200 || true
