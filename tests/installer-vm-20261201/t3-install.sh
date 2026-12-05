#!/bin/bash
# In the VM as root: put the v0.2.3 release images (the files the release
# manifest names; the installer checks size and SHA-256) into the installer's
# download cache, since GitHub serves about 58 KB/s here, then run the
# installer as the GUI runs it through pkexec: helper install --software (the
# VM has no 3D GPU). Writes /root/install.jsonl and prints the steps.
set -u
mkdir -p /var/cache/waydroid-desktop
chmod 755 /var/cache/waydroid-desktop
for name in system vendor; do
    [ -e /root/$name.img.zst ] && install -m 0644 /root/$name.img.zst /var/cache/waydroid-desktop/$name.img.zst
done
ls -la /var/cache/waydroid-desktop
start=$(date +%s)
/usr/libexec/waydroid-desktop-helper install --software > /root/install.jsonl 2>&1
code=$?
echo "helper exit $code after $(( $(date +%s) - start )) s"
python3 - /root/install.jsonl <<'EOF'
import json
import sys
for line in open(sys.argv[1], errors="replace"):
    try:
        event = json.loads(line)
    except ValueError:
        print("  [raw]", line.rstrip()[:200])
        continue
    progress = event.get("progress")
    mark = "%3.0f%%" % (100 * progress) if isinstance(progress, (int, float)) else "    "
    print(" ", mark, event.get("event", ""), str(event.get("message", ""))[:180])
EOF
ls -la /var/lib/waydroid/ /etc/waydroid-extra/images/ 2>&1 | head -20
dpkg-query -W -f '${Package} ${Version}\n' waydroid lxc weston gbinder-python 2>&1
