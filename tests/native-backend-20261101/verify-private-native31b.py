from remote import *
import json,hashlib
expected=json.loads((BASE/'evidence/native31b-hashes.json').read_text())
script='''from pathlib import Path
import hashlib,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101/native31b')
actual={n:hashlib.sha256((b/n).read_bytes()).hexdigest() for n in EXPECTED}
assert actual==EXPECTED,(actual,EXPECTED)
print(json.dumps(actual))
'''.replace('EXPECTED',repr(expected))
r=subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode())
(BASE/'evidence/private-native31b-verification.json').write_bytes(r)
print('All five private device binaries match frozen native31b artifacts')
