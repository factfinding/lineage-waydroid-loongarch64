from pathlib import Path
import subprocess,time,json,sys
B=Path('/var/lib/waydroid/deploy-backups/20261025-vulkan');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];arch=sys.argv[1] if len(sys.argv)>1 else 'la64';pkg='org.example.vulkanprobe.'+arch;d='/data/local/tmp/vulkan-20261025'
def a(args,check=True):return subprocess.run(A+args,capture_output=True,text=True,check=check,timeout=30)
a(['am','force-stop',pkg]);a(['run-as',pkg,'rm','-f','files/go','files/result'],False)
print(a(['am','start','-W','-n',pkg+'/org.example.vulkanprobe.MainActivity']).stdout,flush=True)
pid=a(['pidof',pkg]).stdout.strip();assert pid.isdigit();ns='installed-driver'
a(['run-as',pkg,'touch','files/go'])
result=''
for i in range(45):
 r=a(['run-as',pkg,'cat','files/result'],False)
 if r.returncode==0:result=r.stdout;break
 time.sleep(1)
log=a(['logcat','-d','--pid='+pid,'-s','VulkanProbe']).stdout
maps=a(['cat','/proc/'+pid+'/maps'],False).stdout
(B/('installed-app-'+arch+'.log')).write_text(log)
(B/('installed-app-'+arch+'-maps.log')).write_text('\n'.join(l for l in maps.splitlines() if 'vulkan' in l or 'vkprobe' in l))
(B/('installed-app-'+arch+'.json')).write_text(json.dumps({'pid':pid,'namespace':ns,'result':result,'log':log},indent=2));print(log,flush=True);print(result,flush=True)
assert result=='RESULT=0',result
assert 'PASS Android surface/swapchain' in log
print('APP PASS',arch,flush=True)
