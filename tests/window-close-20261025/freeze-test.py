from pathlib import Path
import subprocess,json,time
B=Path('/var/lib/waydroid/deploy-backups/20261025-window-close');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];U=['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus']
def cmd(c,t=15):return subprocess.check_output(c,text=True,timeout=t)
def pids():return cmd(A+['pidof','surfaceflinger','system_server','android.hardware.graphics.composer@2.1-service','zygote64']).strip()
def windows(action='list'):return json.loads(cmd(U+['python3',str(B/'windows.py'),action]))
old=pids();r={'before_pids':old,'explicit_freeze':True};r['close']=windows('close-main');assert r['close'].get('closed');time.sleep(2)
try:
 cmd(['lxc-freeze','-P','/var/lib/waydroid/lxc','-n','waydroid']);r['frozen_state']=cmd(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s']);assert 'FROZEN' in r['frozen_state']
 with (B/'freeze-launch.log').open('w') as f:subprocess.Popen(U+['waydroid'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
 start=time.monotonic();deadline=start+30
 while time.monotonic()<deadline:
  w=windows()
  if len([v for v in w['windows'] if v['resourceClass'].lower()=='waydroid'])==1:break
  time.sleep(.5)
 else:raise AssertionError('Frozen container did not reopen')
 r['reopen_seconds']=time.monotonic()-start;r['after_pids']=pids();assert r['after_pids']==old
 s=cmd(A+['dumpsys','SurfaceFlinger','--list'],8);assert 'DUMP TIMEOUT' not in s
 r['after_state']=cmd(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s']);assert 'RUNNING' in r['after_state'];r['passed']=True
finally:
 subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
 (B/'freeze-test.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
