#!/bin/bash
# In the VM as root, as a new user would: install waydroid-desktop from the
# local package with apt-get (repository metadata refreshed first), then run
# the environment check and the install plan as the desktop user. $1 names
# the result (e.g. 16k). The package is /root/waydroid-desktop_*.deb.
set -u
tag=${1:-run}
echo "== kernel $(uname -r), page size $(getconf PAGESIZE)"
if ! dpkg-query -W -f '${Version}' waydroid-desktop > /dev/null 2>&1; then
    apt-get update -q 2>&1 | tail -2
    DEBIAN_FRONTEND=noninteractive apt-get install -y /root/waydroid-desktop_*.deb > /root/apt-install.log 2>&1
    echo "apt-get exit $?"
    grep -E "^(Setting up|Unpacking|E:|Err)" /root/apt-install.log | cut -c1-100 | head -40
    grep -c "^Setting up" /root/apt-install.log | sed 's/^/packages set up: /'
fi
echo "waydroid-desktop $(dpkg-query -W -f '${Version}' waydroid-desktop)"
su - tester -c "waydroid-desktop doctor" > /root/doctor-$tag.json 2> /root/doctor-$tag.err
echo "doctor exit $?"
python3 - /root/doctor-$tag.json <<'EOF'
import json
import sys
report = json.load(open(sys.argv[1]))
print("kernel", report.get("kernel"), "|", report.get("distro", {}).get("PRETTY_NAME"))
for check in report.get("checks", []):
    print("  %-8s %-14s %s" % (check.get("state"), check.get("id"), check.get("detail")))
EOF
su - tester -c "waydroid-desktop plan" 2>&1 | head -20
