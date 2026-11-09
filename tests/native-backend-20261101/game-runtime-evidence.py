from pathlib import Path
import subprocess,json,re,time
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args):return subprocess.check_output(a+args,text=True,timeout=30)
pid=call(['pidof','com.miHoYo.ys.bilibili']).strip();assert pid.isdigit()
s=call(['logcat','-d','--pid='+pid,'-v','threadtime']);(b/'game82-runtime.log').write_text(s)
r={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'pid':pid,'candidate_sha256':call(['sha256sum','/system/lib64/libberberis_arm64.so']).split()[0],'global':call(['getprop','berberis.unified_native']).strip(),'package_override':call(['getprop','berberis.unified_native.com.miHoYo.ys.bilibili']).strip(),'native_regions_max':max([int(x) for x in re.findall(r'unified_regions=(\d+)',s)]+[0]),'fatal_lines':[l for l in s.splitlines() if any(x in l for x in ['Fatal signal','FATAL EXCEPTION','Abort message','ANR in'])],'maps':[l for l in call(['cat','/proc/'+pid+'/maps']).splitlines() if 'libberberis_arm64' in l]}
(b/'game82-runtime.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
