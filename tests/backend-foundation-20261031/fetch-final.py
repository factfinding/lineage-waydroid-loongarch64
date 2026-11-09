from remote import *
import json,base64,hashlib
script='''from pathlib import Path
import json,base64,hashlib
b=Path(LOG);out={}
for p in b.iterdir():
 if p.is_file() and (p.name.startswith('build-') and p.suffix in ['.log','.exit'] or p.name.endswith('-hashes.json')):
  out[p.name]=base64.b64encode(p.read_bytes()).decode()
root=Path(ROOT)/'frameworks/libs/binary_translation'
for n,h in EXPECTED.items(): assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h,n
candidate=json.loads((b/'foundation2-hashes.json').read_text())['libberberis_arm64.so']
actual=hashlib.sha256((Path(ROOT)/'out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest()
assert actual==candidate,(actual,candidate)
out['source-product-verification.json']=base64.b64encode(json.dumps({'source_files_matched':len(EXPECTED),'product_matches_tested_candidate':actual}).encode()).decode()
print(json.dumps(out))
'''.replace('LOG',repr(LOG)).replace('ROOT',repr(ROOT)).replace('EXPECTED',repr({n:m['after'] for n,m in json.loads((BASE/'manifest.json').read_text()).items()}))
r=subprocess.check_output(SSH+['python3 -'],input=script.encode());data=json.loads(r)
for n,v in data.items():(BASE/'evidence'/n).write_bytes(base64.b64decode(v))
print('Collected',len(data),'build/identity artifacts; all scoped source hashes match')
script="from pathlib import Path\nimport base64,json\nb=Path('/home/noctis/.local/share/waydroid/data/local/tmp/backend-foundation-20261031')\nprint(json.dumps({n+ext:base64.b64encode((b/(n+ext)).read_bytes()).decode() for n in ['cross-exec','large-aot'] for ext in ['.log','.exit']}))\n"
r=subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode())
for n,v in json.loads(r).items():(BASE/'evidence'/n).write_bytes(base64.b64decode(v))
print('Collected independent cache/AOT tests')
