from remote import *
mode=sys.argv[1];assert mode in ['baseline','candidate','global']
code=(BASE/'application-smoke.py').read_text()
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
if MODE!='baseline':
 import json
 tag=json.loads((b/'app-acceptance-candidate.json').read_text())['candidate']
 assert (b/('special-'+tag+'.exit')).read_text().strip()=='0'
 assert Path('/var/lib/waydroid/deploy-backups/20261102-unified-native/controlled-postdeploy.json').exists()
else:assert (b/'special-native79.exit').read_text().strip()=='0'
p=b/'application-smoke.py';p.write_text(CODE)
assert not (b/('applications-'+MODE+'.exit')).exists()
with (b/('applications-'+MODE+'.log')).open('wb') as f:
 child=subprocess.Popen(['python3',str(p),MODE],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('CODE',repr(code)).replace('MODE',repr(mode)),True)
