from pathlib import Path
import subprocess,sys
b=Path(__file__).parent
ssh=['ssh','-S','/tmp/codex-bridge-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18']
name=sys.argv[1]; assert '/' not in name and name.endswith('.py')
if '--background' in sys.argv:
 script="""import pathlib,subprocess
b=pathlib.Path('/var/lib/waydroid/deploy-backups/20261025-async-preinstall')
n=NAME
(b/n).write_text(SOURCE)
with (b/(n+'.log')).open('w') as f:
 p=subprocess.Popen(['python3','-u',str(b/n)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(n,p.pid)
""".replace('NAME',repr(name)).replace('SOURCE',repr((b/name).read_text()))
else:script=(b/name).read_text()
subprocess.run(ssh+['ssh la64-root python3 -'],input=script.encode(),check=True)
