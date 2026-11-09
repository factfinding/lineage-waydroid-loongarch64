from remote import *
import json,hashlib,time
b=BASE/'evidence';rows=json.loads((b/'applications-candidate.json').read_text())['rows'];old={r['package']:r for r in json.loads((b/'applications-baseline.json').read_text())['rows']};game=json.loads((b/'game82-runtime.json').read_text());sha=game['candidate_sha256']
assert len(rows)==27 and not game['fatal_lines'] and game['native_regions_max']>0
assert all(r['installed_sha256']==sha and not r.get('harness_error') for r in rows)
assert all(r.get('pids') or not old[r['package']].get('pids') for r in rows)
assert 'am_anr' not in (b/'applications-candidate-events.log').read_text()
r={'accepted':True,'candidate':'native82','candidate_sha256':sha,'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'scope':'Parity with existing 156 overlapping legacy method entries plus inline TLS/HINT; not exhaustive ARM ISA or all Android app paths.','full_suite':{'passed':4336,'conditional_skips':16},'application_launches':27,'alive_matching_baseline':26,'native_positive_launches':25,'known_baseline_failure':'Clash Royale Java nrjdxzrqs.X / 02; identical original runtime failure.','game_acceptance':{'world':'Liyue','rendering':'Character, hair and environment visually normal in saved screenshots; camera changed after swipe; same live process.','native_regions_max':game['native_regions_max'],'fatal_lines':[],'screenshots':['game82world3.png','game82interaction.png'],'limitations':'Short representative session, not an endurance or FPS benchmark.'},'startup_tradeoff':{'conditions':'Same native82 runtime, per-app off/on, warm pair then two alternating measured pairs; global system AOT still off during canary.','extra_median_ms':{'dav1d':40,'antutu3d':75.5,'chrome':351,'bili':-774,'genshin':328},'decision':'Accept modest startup overhead with functional parity and all established hot-throughput gates passed. No universal startup speedup claim.'},'microperformance':'8 generic workloads and 5 captured hotpaths passed previously selected <=3% time-regression gate; not game FPS.','evidence_sha256':{n:hashlib.sha256((b/n).read_bytes()).hexdigest() for n in ['applications-candidate.json','applications-pairs.json','applications-candidate-events.log','game82-runtime.json','game82world3.png','game82interaction.png']}}
(b/'application-acceptance.json').write_text(json.dumps(r,indent=2)+'\n')
run('''from pathlib import Path
import subprocess,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
assert json.loads((b/'app-acceptance-candidate.json').read_text())['sha256']==RECORD['candidate_sha256']
subprocess.run(a+['am','force-stop','com.miHoYo.ys.bilibili'],check=True)
for k,v in json.loads((b/'game-acceptance-saved.json').read_text()).items():
 subprocess.run(a+['setprop',k,v],check=True)
 assert subprocess.check_output(a+['getprop',k],text=True).strip()==v
(b/'application-acceptance.json').write_text(json.dumps(RECORD,indent=2))
print('Application acceptance recorded; temporary game properties restored.')
'''.replace('RECORD',repr(r)),True)
