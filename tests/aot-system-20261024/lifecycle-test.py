import pathlib,subprocess,json,time,re,traceback,hashlib
B=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/aot-system-20261024');P='com.example.berberisaotfixture';A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];REPORT=[]
def a(*cmd,timeout=120):
 subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
 r=subprocess.run(A+list(cmd),capture_output=True,text=True,timeout=timeout)
 assert r.returncode==0,(cmd,r.returncode,r.stdout,r.stderr)
 return r.stdout+r.stderr
def record(name,**values):
 item={'test':name,**values};REPORT.append(item);print(json.dumps(item),flush=True);(B/'lifecycle-results.json').write_text(json.dumps(REPORT,indent=2))
def wait(test,seconds=50):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  v=test()
  if v:return v
  time.sleep(1)
 raise AssertionError('Condition timed out')
def manifest():return (B/'lifecycle-store/packages').read_text()
def path():
 r=subprocess.run(A+['pm','path',P],capture_output=True,text=True,timeout=15)
 assert r.returncode in (0,1),(r.stdout,r.stderr)
 return r.stdout.strip().removeprefix('package:')
def resources():
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   c=(p/'cmdline').read_bytes()
   if c.startswith(b'/data/local/tmp/aot-system-20261024/candidate/berberis_aot'):
    status=(p/'status').read_text();record('service credentials',command=c.replace(b'\0',b' ').decode(),status='\n'.join(s for s in status.splitlines() if s.startswith(('Uid:','Gid:','Cap','NoNewPrivs:'))))
  except OSError:pass
try:
 wait(lambda:a('getprop','sys.boot_completed').strip()=='1',120)
 assert a('getprop','init.svc.berberis_aot_test').strip()=='running'
 assert '/system/priv-app/' in a('pm','path','com.android.berberis.aot')
 assert 'PERSISTENT' in a('dumpsys','package','com.android.berberis.aot'), 'Stale parsed manifest'
 record('persistent PackageMonitor coordinator active')
 wait(lambda:(B/'lifecycle-store/packages').exists());record('automatic boot reconciliation',rows=len(manifest().splitlines())-1)
 resources()
 preloaded=path()
 if not preloaded:
  record('restoring bootstrap fixture');a('pm','install-existing','--user','0',P);preloaded=path()
 assert preloaded.startswith('/system/app/BerberisAotFixture/')
 wait(lambda:preloaded in manifest())
 r=a('pm','uninstall','--user','0',P);assert 'Success' in r,r
 wait(lambda:preloaded not in manifest())
 record('preloaded fixture removed for user',path=preloaded)
 r=a('pm','install-existing','--user','0',P);assert 'installed' in r,r
 old=path();uid=int(re.search(r'uid:(\d+)',a('pm','list','packages','-U',P)).group(1))
 wait(lambda:f'{uid}\t{old}\n' in manifest());record('PACKAGE_ADDED reconciled',uid=uid,path=old)
 stamp=(B/'lifecycle-store/packages').stat().st_mtime_ns
 r=a('pm','install','-t','--skip-verification','-r','/data/local/tmp/aot-system-20261024/candidate/fixture-2.apk');assert 'Success' in r,r
 new=path();assert new!=old
 wait(lambda:new in manifest() and old not in manifest());record('PACKAGE_REPLACED reconciled',uid=uid,old_path=old,new_path=new)
 r=a('pm','uninstall','--user','0',P);assert 'Success' in r,r
 wait(lambda:new not in manifest());record('PACKAGE_REMOVED reconciled',uid=uid,path=new)
 # Fresh service restart loads persisted authoritative membership and triggers
 # init's automatic restart without replacing the framework or runtime library.
 pid=None
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   c=(p/'cmdline').read_bytes()
   if c.startswith(b'/data/local/tmp/aot-system-20261024/candidate/berberis_aot\0') and b'lifecycle-store' in c:pid=int(p.name);break
  except OSError:pass
 import os,signal
 assert pid;os.kill(pid,signal.SIGKILL)
 wait(lambda:a('getprop','init.svc.berberis_aot_test').strip()=='running' and not pathlib.Path('/proc/'+str(pid)).exists(),15)
 record('init restart',old_pid=pid,manifest_retained=(B/'lifecycle-store/packages').exists())
 record('complete',passed=True)
except Exception:
 record('failure',traceback=traceback.format_exc());raise
finally:
 (B/'lifecycle-logcat.txt').write_text(a('logcat','-d','-s','BerberisAotManager:V','AndroidRuntime:E'))
