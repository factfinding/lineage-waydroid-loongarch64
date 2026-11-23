#!/bin/bash
# Installs waydroid-desktop 0.8.0 on the device (apt-get, local deb; never the
# desktop installer's `install` operation) and removes the touch probe app with
# its property and the temporary capture files. Runs on the dev box
# (user-approved 2026-11-23: "干吧").
cd ~/aosp-la64
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
DEB=waydroid-desktop/dist/waydroid-desktop_0.8.0_aosc_loongarch64.deb
want=$(sha256sum $DEB | cut -c1-64)
echo "deb $want"
scp -q -o ServerAliveInterval=15 $DEB la64-root:/root/waydroid-desktop_0.8.0_aosc_loongarch64.deb
have=$($SSH la64-root "sha256sum /root/waydroid-desktop_0.8.0_aosc_loongarch64.deb" | cut -c1-64)
[ "$have" = "$want" ] || { echo "transfer mismatch: $have"; exit 1; }
echo "installed before: $($SSH la64-root "dpkg-query -W -f '\${Version}' waydroid-desktop")"
$SSH la64-root "DEBIAN_FRONTEND=noninteractive apt-get install -y /root/waydroid-desktop_0.8.0_aosc_loongarch64.deb 2>&1 | tail -6"
echo "installed after: $($SSH la64-root "dpkg-query -W -f '\${Version}' waydroid-desktop")"
$SSH la64-root "grep -c app_properties /usr/lib/waydroid-desktop/waydroid_desktop/berberis.py; ls /usr/lib/waydroid-desktop/waydroid_desktop/app_props.py"
echo "== status helper (as the desktop user, no password)"
$SSH la64-device "XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus timeout 90 pkexec /usr/libexec/waydroid-desktop-berberis status" > logs/touch-click-20261123/desktop-status.json 2>&1
python3 - logs/touch-click-20261123/desktop-status.json <<'EOF'
import json, sys
text = open(sys.argv[1]).read()
try:
    value = json.loads(text)
except ValueError:
    print("status not JSON:", text[-300:])
    raise SystemExit
props = value.get("app_props")
print("aot mode", value.get("aot", {}).get("mode"), "apps", len(value.get("aot", {}).get("apps", [])))
print("app_props", json.dumps(props, ensure_ascii=False)[:600] if props else props)
EOF
echo "== probe cleanup"
$SSH la64-root "$LXC /system/bin/pm uninstall org.waydroid.touchcompatprobe; $LXC /system/bin/setprop persist.waydroid.fake_touch.org.waydroid.touchcompatprobe ''; echo \"prop=[\$($LXC /system/bin/getprop persist.waydroid.fake_touch.org.waydroid.touchcompatprobe)]\"; $LXC /system/bin/rm -f /data/local/tmp/touch-probe.apk; rm -f /root/touch-probe.apk /root/touch-capture.txt /root/ptr-strace.txt /root/ptr-events.txt /root/ptr-strace.sh /root/decode_ptr.py /root/gb-aot.sh /root/gb-aot2.sh /root/gb-aot3.sh /root/gb-aot-status.json /root/pm-now.txt /home/noctis/framework-candidate.jar /root/waydroid-desktop_0.8.0_aosc_loongarch64.deb; echo removed"
echo done
