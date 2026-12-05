#!/bin/bash
# Post-install checks for the v0.3.0 image pair on the device (run as root).
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
echo "incremental $($LXC /system/bin/getprop ro.build.version.incremental) date $($LXC /system/bin/getprop ro.build.date)"
echo "berberis props set: $($LXC /system/bin/getprop | grep -c '^\[berberis\.')"
for p in unified_native lazy_flags region_optimization native_fp deferred_fpsr_flags host_libm leaf_host_calls aot_function_units; do
    printf '  %s=%s' $p "$($LXC /system/bin/getprop berberis.$p)"
done; echo
echo "--- container files vs image"
for f in /system/lib64/libberberis_arm64.so /system/framework/framework.jar /system/framework/services.jar \
         /system/system_ext/priv-app/SystemUI/SystemUI.apk /system/priv-app/BerberisAotManager/BerberisAotManager.apk \
         /system/framework/org.lineageos.platform.jar /vendor/lib64/hw/hwcomposer.waydroid.so /system/bin/surfaceflinger; do
    echo "$($LXC /system/bin/sha256sum $f | cut -c1-16)  $f"
done
echo "--- overlay files now: $(find /var/lib/waydroid/overlay_rw -type f | wc -l)"
find /var/lib/waydroid/overlay_rw -type f | head -5
echo "--- processes"
for p in zygote64 system_server surfaceflinger com.android.systemui berberis_aot; do
    printf '  %s=%s' $p "$($LXC /system/bin/pidof $p)"
done; echo
zp=$($LXC /system/bin/pidof zygote64)
echo "zygote64 maps libberberis: $($LXC /system/bin/grep -c libberberis_arm64 /proc/$zp/maps)"
echo "--- crash buffer"
$LXC /system/bin/logcat -b crash -d | head -20
echo "--- AOT manager"
$LXC /system/bin/logcat -d -s BerberisAotManager | grep -E "Reconciled|rejected|protocol|error" | tail -4
