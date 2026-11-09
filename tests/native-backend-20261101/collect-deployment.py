from remote import *
import json,base64
script='''from pathlib import Path
import json,base64
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native')
names=['before.json','controlled-deployed.json','controlled-postdeploy.json','global-config.json','global-postdeploy.json','rollback.py']
print(json.dumps({n:base64.b64encode((b/n).read_bytes()).decode() for n in names if (b/n).exists()}))
'''
r=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode()))
for n,v in r.items():(BASE/'evidence'/('deployment-'+n)).write_bytes(base64.b64decode(v))
print('Collected',len(r),'deployment and rollback records')
