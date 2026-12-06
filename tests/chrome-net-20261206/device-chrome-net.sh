#!/bin/bash
# On the device as root, read-only: why Chrome in Waydroid cannot load pages.
# Host routing and policy rules (proxy TUN), the Waydroid NAT and forward
# rules, then from inside the container: DNS answers, ping and TCP 443
# connects to a domestic and a foreign site, and Android's view of the
# network (validation, private DNS, proxy).
set -u
P=/var/lib/waydroid/lxc
O=/root/chrome-net-20261206
mkdir -p $O
a() { timeout 30 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
echo "== host: ip rule"
ip rule | head -12
echo "== host: main and TUN tables (default routes)"
ip route show table all | grep -E '^default|Meta|198\.18' | head -12
echo "== host: forwarding, rp_filter"
sysctl -n net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.waydroid0.rp_filter 2>/dev/null | tr '\n' ' '; echo
echo "== host: nft rules mentioning waydroid0 / 192.168.240 / masquerade"
nft list ruleset 2>/dev/null | grep -nE 'waydroid0|192\.168\.240|masquerade' | head -12
echo "== host: resolv.conf"
grep -v '^#' /etc/resolv.conf | head -4
echo "== container: Chrome"
a dumpsys package com.android.chrome | grep -E 'versionName|primaryCpuAbi' | head -2
a pidof com.android.chrome
echo "== container: DNS and reachability"
for h in www.baidu.com www.google.com; do
    echo "-- $h: $(a ping -c 1 -W 3 $h 2>&1 | head -2 | tr '\n' ' ' | cut -c1-150)"
    a nc -z -w 5 $h 443 > /dev/null 2>&1 && echo "   tcp 443 ok" || echo "   tcp 443 FAILED"
done
echo "== container: Android network state"
a dumpsys connectivity 2>/dev/null | grep -E 'NetworkAgentInfo\{|VALIDATED|PARTIAL_CONNECTIVITY|CAPTIVE|Private DNS|PrivateDnsMode|validation' | head -8 | cut -c1-220
a settings get global private_dns_mode
a settings get global http_proxy
a screencap -p /data/local/tmp/chrome.png && a cat /data/local/tmp/chrome.png > $O/screen.png
