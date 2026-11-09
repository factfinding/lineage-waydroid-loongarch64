from remote import *
code='''from pathlib import Path
import time,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
for i in range(450):
 if (b/'applications-candidate.exit').exists():break
 time.sleep(2)
assert (b/'applications-candidate.exit').read_text().strip()=='0'
baseline={r['package']:r for r in json.loads((b/'applications-baseline.json').read_text())['rows']}
rows=json.loads((b/'applications-candidate.json').read_text())['rows'];assert len(rows)==len(baseline)
for row in rows:
 assert not row.get('harness_error'),row
 assert not baseline[row['package']]['pids'] or row['pids'],row['package']
'''+(BASE/'application-pairs.py').read_text()
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');p=b/'application-pairs.py'
assert not (b/'applications-pairs.exit').exists();p.write_text(CODE)
with (b/'applications-pairs.log').open('w') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('CODE',repr(code)),True)
