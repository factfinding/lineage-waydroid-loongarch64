from pathlib import Path
import subprocess,json,time,traceback
B=Path('/var/lib/waydroid/deploy-backups/20261025-window-close');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];U=['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus'];rows=[]
def command(args,timeout=20):
 r=subprocess.run(args,capture_output=True,text=True,timeout=timeout);assert r.returncode==0,(args,r.stdout[-1500:],r.stderr[-1500:]);return r.stdout

def windows(action='list'):return json.loads(command(U+['python3',str(B/'windows.py'),action]))
def launch():
 with (B/'test-desktop-launch.log').open('ab') as f:subprocess.Popen(U+['waydroid'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
def wait_window(present,seconds=30):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  w=windows();main=[v for v in w['windows'] if v['resourceClass'].lower()=='waydroid']
  if len(main)==(1 if present else 0):return w
  time.sleep(.5)
 raise AssertionError(('Window condition timed out',present,w))
def pids():
 rows=[]
 for line in command(A+['ps','-A','-o','PID,PPID,NAME']).splitlines()[1:]:
  f=line.split()
  if len(f)==3 and ((f[2] in ['zygote64','surfaceflinger','android.hardware.graphics.composer@2.1-service'] and f[1]=='1') or f[2]=='system_server'):rows.append(line.strip())
 return rows
def response():
 start=time.monotonic();s=command(A+['dumpsys','SurfaceFlinger','--list'],8);assert 'DUMP TIMEOUT' not in s;return time.monotonic()-start
try:
 deadline=time.monotonic()+180
 while time.monotonic()<deadline:
  subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
  if command(A+['getprop','sys.boot_completed']).strip()=='1':break
  time.sleep(3)
 else:raise AssertionError('boot timeout')
 launch();initial=wait_window(True);baseline=pids();assert len(baseline)==4,baseline
 crash_before=command(A+['logcat','-b','crash','-d','-v','threadtime']);(B/'ui-crash-before.log').write_text(crash_before)
 for i in range(8):
  row={'round':i,'app':'settings' if i%2 else 'launcher','before':windows(),'pids':pids(),'surface_seconds':response()};assert row['pids']==baseline
  if i%2:command(A+['am','start','-W','-a','android.settings.SETTINGS'],40)
  else:command(A+['input','keyevent','HOME'])
  time.sleep(1)
  row['close']=windows('close-main');assert row['close'].get('closed')
  wait_window(False)
  # Include idle suspension, but do not unfreeze manually: the menu entry must
  # resume the container itself just as it does for the user.
  time.sleep(35 if i==7 else 3)
  row['closed_state']=command(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s']).strip()
  start=time.monotonic();launch();row['reopened']=wait_window(True,45);row['reopen_seconds']=time.monotonic()-start
  row['after_pids']=pids();assert row['after_pids']==baseline,row
  row['after_surface_seconds']=response()
  rows.append(row);(B/'ui-rounds.json').write_text(json.dumps(rows,indent=2));print('round',i,'passed',row['closed_state'],'reopen',round(row['reopen_seconds'],3),flush=True)
 crash=command(A+['logcat','-b','crash','-d','-v','threadtime']);(B/'ui-crash-after.log').write_text(crash)
 assert crash==crash_before,'New crash records'
 command(A+['input','keyevent','HOME']);wait_window(True)
 (B/'ui-test.exit').write_text('0');print('All close/reopen cycles passed; framework PIDs unchanged',flush=True)
except BaseException:
 (B/'ui-test.exit').write_text('1');traceback.print_exc();raise
