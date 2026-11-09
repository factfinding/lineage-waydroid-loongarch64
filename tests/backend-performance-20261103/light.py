from pathlib import Path
import sys,subprocess,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import SSH
b=Path(__file__).resolve().parent;tag=sys.argv[1];assert tag.isalnum()
r=subprocess.run(SSH+['ssh la64-root python3 -'],input=(b/'light-device.py').read_bytes(),capture_output=True,timeout=60);assert r.returncode==0,r.stderr.decode()
d=json.loads(r.stdout);(b/'evidence'/(tag+'.json')).write_text(json.dumps(d,indent=2));print(json.dumps({k:v for k,v in d.items() if k not in ('raw','present_timestamps')},indent=2))
