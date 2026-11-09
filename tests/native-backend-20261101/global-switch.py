from pathlib import Path
import subprocess,json,hashlib,os,time,shutil
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native');root=Path('/var/lib/waydroid')
t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
before=json.loads((b/'before.json').read_text());plan=json.loads((t/'app-acceptance-candidate.json').read_text());accept=json.loads((t/'application-acceptance.json').read_text())
assert accept['accepted'] is True and accept['candidate_sha256']==plan['sha256']
assert (b/'controlled-postdeploy.json').exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(root/'overlay_rw/system/system/lib64/libberberis_arm64.so')==plan['sha256']
for n,h in before['config'].items():assert sha(root/n)==h,n
assert not (b/'global-config.json').exists()
values={}
for n in ['waydroid.cfg','waydroid_base.prop']:
 text=(root/n).read_text();assert 'berberis.unified_native' not in text
 if n=='waydroid.cfg':
  lines=text.splitlines(keepends=True);index=next(i for i,l in enumerate(lines) if l.strip()=='[properties]')
  lines.insert(index+1,'berberis.unified_native = 1\n');text=''.join(lines)
 else:text=text.rstrip('\n')+'\nberberis.unified_native=1\n'
 values[n]=text
# Record both intended hashes before mutating either file, so rollback can
# restore the original configuration even after a partially completed write.
config_record={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'sha256':{n:hashlib.sha256(text.encode()).hexdigest() for n,text in values.items()},'candidate_sha256':plan['sha256'],'state':'prepared'}
(b/'global-config.json').write_text(json.dumps(config_record,indent=2))
# Stop processes before changing their shared backend policy.
subprocess.run(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','session','stop'],check=True,timeout=60)
try:
 state=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True);assert 'STOPPED' in state
 for n,text in values.items():
  p=root/n;tmp=p.with_name(p.name+'.unified-config');assert not tmp.exists();shutil.copy2(p,tmp)
  with tmp.open('w') as f:f.write(text);f.flush();os.fsync(f.fileno())
  os.replace(tmp,p)
 os.sync();assert all(sha(root/n)==h for n,h in config_record['sha256'].items());config_record['state']='applied';(b/'global-config.json').write_text(json.dumps(config_record,indent=2))
finally:
 with open('/home/noctis/waydroid-unified-native-20261102.log','ab') as log:
  subprocess.Popen(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','show-full-ui'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print('Global backend policy enabled in persistent Waydroid configuration; awaiting boot verification.')
