from pathlib import Path
import subprocess,os
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
pid=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-pH'],text=True).strip()
cmd=['gdb','-q','-nx','-batch','-iex','set debuginfod enabled off','-iex','set sysroot /proc/'+pid+'/root',str(b/'native23/tests'),str(b/'native23-full.core')]
for c in ['set pagination off','x/8i $pc-12','bt 18','x/120gx $sp+96']:
 cmd+=['-ex',c]
env=dict(os.environ,DEBUGINFOD_URLS='')
r=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=50)
(b/'native23-core-root-debug.log').write_text(r.stdout+r.stderr);print(r.stdout[:13000])
