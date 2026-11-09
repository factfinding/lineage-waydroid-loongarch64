from pathlib import Path
import sys,json,base64,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import run,ROOT
b=Path(__file__).resolve().parent;src=b.parent/'native-backend-20261101/source'
old=json.loads((b/('synced.json' if (b/'synced.json').exists() else 'baseline-hashes.json')).read_text())
payload={n:base64.b64encode((src/n).read_bytes()).decode() for n in old}
script="""from pathlib import Path
import hashlib,base64
r=Path(ROOT)/'frameworks/libs/binary_translation'
for n,h in OLD.items():assert hashlib.sha256((r/n).read_bytes()).hexdigest()==h,n
for n,v in PAYLOAD.items():(r/n).write_bytes(base64.b64decode(v))
print('Optimization source synchronized after baseline verification')
""".replace('ROOT',repr(ROOT)).replace('OLD',repr(old)).replace('PAYLOAD',repr(payload))
run(script)
(b/'synced.json').write_text(json.dumps({n:hashlib.sha256((src/n).read_bytes()).hexdigest() for n in old},indent=2))
