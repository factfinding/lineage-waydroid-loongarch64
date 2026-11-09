from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
core=b/'native23-full.core'
r=subprocess.run(['coredumpctl','dump','27892','--output='+str(core)],capture_output=True,text=True,check=True)
cmd=['gdb','-q','-nx','-batch',str(b/'native23/tests'),str(core)]
for c in ['set pagination off','info registers','x/16i $pc-24','bt','info proc mappings','x/24gx $sp']:
 cmd+=['-ex',c]
r=subprocess.run(cmd,capture_output=True,text=True,timeout=45)
(b/'native23-core-debug.log').write_text(r.stdout+r.stderr)
print((r.stdout+r.stderr)[:18000])
