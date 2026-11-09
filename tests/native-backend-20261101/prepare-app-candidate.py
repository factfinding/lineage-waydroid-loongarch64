from remote import *
import json,hashlib
candidate=sys.argv[1];product=sys.argv[2] if len(sys.argv)>2 else 'product18';assert candidate.isalnum() and product.isalnum()
e=BASE/'evidence';summary=json.loads((e/('summary-'+candidate+'.json')).read_text());hashes=json.loads((e/(candidate+'-hashes.json')).read_text())
assert int(summary['regression']['failures'])==0 and int(summary['regression']['errors'])==0
assert all(v['percent']<3 for v in summary['workloads'].values())
assert all(v['percent']['cpu_ns']<3 for v in summary['hotpaths'].values())
assert (e/('build-'+product+'.exit')).read_text().strip()=='0'
assert (e/('special-'+candidate+'.exit')).read_text().strip()=='0'
identity=json.loads((e/('source-product-verification-'+candidate+'.json')).read_text())
assert identity['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
plan={'candidate':candidate,'sha256':hashes['libberberis_arm64.so'],'product_build':product}
rollback=(BASE/'rollback-app-runtime.py').read_text()
run('''from pathlib import Path
import json,hashlib
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native');t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
assert (b/'before.json').exists()
if (b/'controlled-deployed.json').exists():
 import shutil
 previous=json.loads((b/'controlled-deployed.json').read_text())
 assert previous['candidate']!=PLAN['candidate']
 for n in ['controlled-deployed.json','controlled-postdeploy.json']:
  old=b/n;archive=b/(previous['candidate']+'-'+n);assert not archive.exists();shutil.copy2(old,archive)
plan=PLAN;hashes=HASHES
for n,h in hashes.items():assert hashlib.sha256((t/plan['candidate']/n).read_bytes()).hexdigest()==h,n
(t/'app-acceptance-candidate.json').write_text(json.dumps(plan,indent=2))
(t/('summary-'+plan['candidate']+'.json')).write_text(SUMMARY)
(b/('candidate-'+plan['candidate']+'-hashes.json')).write_text(json.dumps(hashes,indent=2))
(b/'product-build.exit').write_text('0')
(b/'rollback.py').write_text(ROLLBACK)
print('Candidate files, regression, performance and product identity verified for controlled deployment',plan)
'''.replace('PLAN',repr(plan)).replace('HASHES',repr(hashes)).replace('SUMMARY',repr(json.dumps(summary))).replace('ROLLBACK',repr(rollback)),True)
