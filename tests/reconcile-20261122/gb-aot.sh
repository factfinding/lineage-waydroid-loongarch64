#!/bin/sh
# Read-only look at Geekbench's AOT state (run as root on the device).
date
lxc-info -P /var/lib/waydroid/lxc -n waydroid | head -2
A="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
$A /system/bin/sh -c '
pm list packages | grep -i -e geekbench -e primate
for p in $(pm list packages | grep -i -e geekbench -e primate | cut -d: -f2); do
  echo "pid $p: $(pidof $p)"
done
dumpsys activity activities | grep -m1 -i topResumedActivity
getprop berberis.aot_profile_units; getprop berberis.aot_function_units
'
$A /system/bin/berberis_aot ctl status > /root/gb-aot-status.json 2>&1
echo "status bytes $(wc -c < /root/gb-aot-status.json)"
python3 - <<'EOF'
import json
d = json.load(open('/root/gb-aot-status.json'))
print('top-level keys', [k for k in d if k != 'apps'])
for k in ('mode', 'paused', 'workers', 'running', 'queued', 'policy'):
    if k in d: print(k, json.dumps(d[k])[:400])
apps = d.get('apps', {})
items = apps.items() if isinstance(apps, dict) else [(a.get('package'), a) for a in apps]
for name, a in items:
    if name and ('geekbench' in name.lower() or 'primate' in name.lower()):
        print(name, json.dumps(a, ensure_ascii=False)[:3000])
EOF
S=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
ls -la --time-style=+%m-%d_%H:%M:%S $S/policy 2>/dev/null && cat $S/policy
echo "profiles:"
ls -la --time-style=+%m-%d_%H:%M:%S $S/*.profile 2>/dev/null | tail -20
