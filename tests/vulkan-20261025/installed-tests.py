from pathlib import Path
import subprocess,json,time
B=Path('/var/lib/waydroid/deploy-backups/20261025-vulkan');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];d='/data/local/tmp/vulkan-20261025'
out={}
for arch,exe in [('la64',[]),('arm64',['/system/bin/berberis_program_runner_arm64'])]:
 for i in range(3):
  r=subprocess.run(A+exe+[d+'/probe-'+arch],capture_output=True,text=True,timeout=45);out[arch+'-'+str(i)]={'rc':r.returncode,'stdout':r.stdout,'stderr':r.stderr};print(arch,i,r.returncode,r.stdout,flush=True);assert r.returncode==0;assert 'PASS clean teardown' in r.stdout
r=subprocess.run(A+['cmd','gpu','vkjson'],capture_output=True,text=True,timeout=30);j=json.loads(r.stdout);(B/'installed-vkjson.json').write_text(r.stdout);print('system Vulkan devices',len(j['devices']),flush=True);assert j['devices']
(B/'installed-tests.json').write_text(json.dumps(out,indent=2));print('Installed standalone tests PASS',flush=True)
