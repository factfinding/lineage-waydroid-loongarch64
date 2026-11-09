from remote import *
import shutil
tag=sys.argv[1];assert tag.isalnum()
run('''from pathlib import Path
import shutil,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
assert json.loads((b/'app-acceptance-candidate.json').read_text())['candidate']==TAG
for kind in ['candidate','pairs']:
 assert (b/('applications-'+kind+'.exit')).read_text().strip()=='0'
 for p in sorted(b.glob('applications-'+kind+'.*')):
  dst=b/('applications-'+TAG+'-'+kind+p.suffix);assert not dst.exists();p.rename(dst)
p=b/'applications-candidate-events.log'
if p.exists():p.rename(b/('applications-'+TAG+'-candidate-events.log'))
print('Preserved completed application round',TAG)
'''.replace('TAG',repr(tag)),True)
for kind in ['candidate','pairs']:
 for p in (BASE/'evidence').glob('applications-'+kind+'.*'):
  dst=p.with_name('applications-'+tag+'-'+kind+p.suffix);assert not dst.exists();shutil.copy2(p,dst)
