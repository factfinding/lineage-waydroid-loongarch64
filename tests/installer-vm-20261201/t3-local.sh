#!/bin/bash
# In the VM as root: install from downloaded images, as a user without a fast
# GitHub connection would. The release files (system.img.zst, vendor.img.zst)
# are in DIR (default ~tester/Downloads/waydroid) and the installer's cache
# is empty. Runs the helper as the control center runs it through pkexec
# ("使用已下载的镜像…"): install --software --images DIR (the VM has no 3D
# GPU). Writes /root/install.jsonl and prints the steps.
set -u
dir=${1:-/home/tester/Downloads/waydroid}
ls -la "$dir"
ls -la /var/cache/waydroid-desktop 2>&1 | head -5
start=$(date +%s)
/usr/libexec/waydroid-desktop-helper install --software --images "$dir" > /root/install.jsonl 2>&1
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
    if event.get("event") == "log":
        continue
    progress = event.get("progress")
    mark = "%3.0f%%" % (100 * progress) if isinstance(progress, (int, float)) else "    "
    print(" ", mark, event.get("event", ""), str(event.get("message", ""))[:180])
EOF
echo "--- images and cache"
(cd /etc/waydroid-extra/images 2>/dev/null && sha256sum system.img vendor.img)
ls -la /var/cache/waydroid-desktop 2>&1 | head -5
grep -E "^images_path" /var/lib/waydroid/waydroid.cfg 2>&1
dpkg-query -W -f '${Package} ${Version}\n' waydroid lxc weston 2>&1
