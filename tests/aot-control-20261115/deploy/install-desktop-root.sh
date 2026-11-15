#!/bin/bash
# Install the AOSC waydroid-desktop package (user-approved 2026-11-15). Runs as
# root on the device. Simulates first and refuses if apt would remove anything.
# Never runs the desktop installer's own "install" operation.
set -u
DEB=/home/noctis/waydroid-desktop_0.3.0_aosc_loongarch64.deb
export DEBIAN_FRONTEND=noninteractive
sha256sum $DEB
apt-get update -qq || { echo "apt-get update failed"; exit 1; }
sim=$(apt-get -s install -y --no-install-recommends "$DEB" 2>&1)
echo "$sim" | grep -E "^(Inst|Remv|Conf)" | cut -c1-120
if echo "$sim" | grep -q "^Remv"; then
    echo "REFUSED: apt would remove packages"
    exit 1
fi
for attempt in 1 2 3 4; do apt-get install -y --no-install-recommends -o Acquire::Retries=5 "$DEB" > /root/waydroid-desktop-install.log 2>&1 && break; echo "attempt $attempt failed"; sleep 10; done
echo "apt exit=$?"
tail -5 /root/waydroid-desktop-install.log
dpkg-query -W -f='${Package} ${Version} ${Architecture} ${Status}\n' waydroid-desktop sway wayvnc weston waydroid
ls -la /usr/libexec/waydroid-desktop-* /usr/share/polkit-1/actions/io.github.factfinding.WaydroidDesktop.policy
pkaction --action-id io.github.factfinding.WaydroidDesktop.berberis-status --verbose 2>&1 | grep -E "implicit active|exec.argv1|exec.path"
pkaction --action-id io.github.factfinding.WaydroidDesktop.berberis-manage --verbose 2>&1 | grep -E "implicit active|exec.argv1"
echo "== helper status (as root, the way pkexec runs it)"
/usr/libexec/waydroid-desktop-berberis status | python3 -c "import json,sys; d=json.load(sys.stdin); a=d['aot']; print('mode', a['mode'], 'apps', len(a['apps']), 'queue', a['queue'], 'jit apps', len(d['jit'] or {}))"
echo "== helper rejects free-form arguments"
/usr/libexec/waydroid-desktop-berberis manage clear "com.x;id" all; echo "exit=$?"
echo "== doctor as the desktop user"
su noctis -c "waydroid-desktop doctor" | python3 -c "import json,sys; r=json.load(sys.stdin); [print(c['id'], c['state'], c['detail'][:70]) for c in r['checks']]"
