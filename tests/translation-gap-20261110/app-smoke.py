#!/usr/bin/env python3
# Runs ON the LA64 host as root. Launch each ARM64 package, wait, and record
# survival, translator mapping, new crash-buffer lines and ANRs.
import json, subprocess, sys, time
L = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
def sh(cmd, timeout=60):
    return subprocess.run(L + ['/system/bin/sh', '-c', cmd], capture_output=True, text=True,
                          timeout=timeout).stdout
packages = sys.argv[1].split(',')
wait = int(sys.argv[2]) if len(sys.argv) > 2 else 25
results = []
for pkg in packages:
    sh(f'am force-stop {pkg}')
    crash_before = len(sh('logcat -b crash -d').splitlines())
    events_before = len(sh('logcat -b events -d -s am_anr am_crash').splitlines())
    # monkey's wrapper does not accept arguments through sh -c in this image;
    # resolve the launcher activity and start it explicitly.
    component = sh(f'cmd package resolve-activity --brief -c android.intent.category.LAUNCHER {pkg} | tail -1').strip()
    start = sh(f'am start -W -n {component} 2>&1', timeout=120) if '/' in component else 'no launcher'
    time.sleep(wait)
    pid = sh(f'pidof {pkg}').strip().split(' ')[0]
    maps = sh(f'grep libberberis_arm64 /proc/{pid}/maps | head -1') if pid else ''
    crash = sh('logcat -b crash -d').splitlines()[crash_before:]
    events = sh('logcat -b events -d -s am_anr am_crash').splitlines()[events_before:]
    focus = sh('dumpsys window | grep -m1 mCurrentFocus').strip()
    r = {'package': pkg, 'alive': bool(pid), 'pid': pid, 'translator_mapped': 'libberberis_arm64' in maps,
         'new_crash_lines': crash[-20:], 'anr_or_crash_events': events[-10:], 'focus': focus[-120:],
         'component': component, 'start': start.strip().splitlines()[-4:]}
    results.append(r)
    total = next((l.split()[-1] for l in r['start'] if l.startswith('TotalTime')), '-')
    print(f"{pkg:40s} alive={r['alive']!s:5s} mapped={r['translator_mapped']!s:5s} crash_lines={len(crash):3d} events={len(events)} start_ms={total}", flush=True)
    sh(f'am force-stop {pkg}')
    time.sleep(2)
json.dump(results, open('/root/app-smoke.json', 'w'), indent=1)
