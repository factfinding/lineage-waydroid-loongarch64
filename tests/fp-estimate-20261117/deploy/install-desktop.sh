#!/bin/bash
# Install waydroid-desktop 0.6.0 (AOSC, user-approved 2026-11-17). Runs as
# root on the device. Simulates first and refuses if apt would remove anything.
# Never runs the desktop installer's own "install" operation.
set -u
DEB=/home/noctis/waydroid-desktop_0.6.0_aosc_loongarch64.deb
export DEBIAN_FRONTEND=noninteractive
sha256sum $DEB
sim=$(apt-get -s install -y --no-install-recommends "$DEB" 2>&1)
echo "$sim" | grep -E "^(Inst|Remv|Conf)" | cut -c1-120
if echo "$sim" | grep -q "^Remv"; then
    echo "REFUSED: apt would remove packages"
    exit 1
fi
for attempt in 1 2 3 4; do apt-get install -y --no-install-recommends -o Acquire::Retries=5 "$DEB" > /root/waydroid-desktop-install.log 2>&1 && break; echo "attempt $attempt failed"; sleep 10; done
tail -3 /root/waydroid-desktop-install.log
dpkg-query -W -f='${Package} ${Version} ${Architecture} ${Status}\n' waydroid-desktop
echo "== helper status reports FZ, NaN and estimate settings"
/usr/libexec/waydroid-desktop-berberis status | python3 -c "import json,sys; d=json.load(sys.stdin); print('aot mode', d['aot']['mode'], 'fz', d.get('fz'), 'nan', d.get('nan'), 'estimate', d.get('estimate'))"
echo "== round trip on a dummy package leaves the configuration unchanged"
before=$(sha256sum /var/lib/waydroid/waydroid.cfg /var/lib/waydroid/waydroid_base.prop | cut -c1-16 | tr '\n' ' ')
/usr/libexec/waydroid-desktop-berberis manage fp-app com.example.FpCheck exact > /dev/null
for p in fz_ignore fast_nan fast_estimate; do
    echo "$p: live=$(lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/getprop berberis.$p.com.example.fpcheck)" \
         "cfg=$(grep -c "$p.com.example.fpcheck" /var/lib/waydroid/waydroid.cfg)" \
         "prop=$(grep -c "$p.com.example.fpcheck" /var/lib/waydroid/waydroid_base.prop)"
done
/usr/libexec/waydroid-desktop-berberis manage fp-app com.example.FpCheck default > /dev/null
after=$(sha256sum /var/lib/waydroid/waydroid.cfg /var/lib/waydroid/waydroid_base.prop | cut -c1-16 | tr '\n' ' ')
echo "before $before"
echo "after  $after"
[ "$before" = "$after" ] && echo "config unchanged" || echo "CONFIG CHANGED"
echo "== helper rejects free-form arguments"
/usr/libexec/waydroid-desktop-berberis manage estimate "on" > /dev/null 2>&1; echo "estimate on exit=$?"
