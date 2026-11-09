from pathlib import Path
import subprocess,json,statistics
b=Path(__file__).parent;ssh=['ssh','-S','/tmp/codex-bridge-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18']
paths={'baseline':'/var/lib/waydroid/deploy-backups/20261025-async-preinstall/baseline-bench.log','candidate':'/home/noctis/.local/share/waydroid/data/local/tmp/async-preinstall-20261025/async-bench.log'}
raw={};med={}
for label,path in paths.items():
 log=subprocess.check_output(ssh+['ssh la64-root cat '+path]).decode();(b/(label+'-bench.log')).write_text(log)
 assert '[  PASSED  ] 1 test.' in log,label
 raw[label]=[json.loads(line[16:]) for line in log.splitlines() if line.startswith('SCHEDULING_COST ')]
 assert len(raw[label])==14
 med[label]={}
 for threads in [1,8]:
  rows=[x for x in raw[label] if x['threads']==threads];assert len(rows)==7
  med[label][threads]={k:statistics.median(x.get(k,0) for x in rows)/1e6 for k in ['load_ns','lock_wait_ns','lock_hold_ns','order_ns','background_order_ns','repeat_load_ns']}
gains={n:(1-med['candidate'][n]['load_ns']/med['baseline'][n]['load_ns'])*100 for n in [1,8]}
gate={'passed':all(x>75 for x in gains.values()) and all(x['order_ns']==0 and x['background_order_ns']>0 for x in raw['candidate']),'median_ms':med,'load_reduction_percent':gains}
(b/'benchmark-results.json').write_text(json.dumps({'raw':raw,**gate},indent=2));(b/'performance-gate.json').write_text(json.dumps(gate,indent=2));print(json.dumps(gate,indent=2))
s="from pathlib import Path; Path('/var/lib/waydroid/deploy-backups/20261025-async-preinstall/performance-gate.json').write_text("+repr(json.dumps(gate))+')'
subprocess.run(ssh+['ssh la64-root python3 -'],input=s.encode(),check=True)
assert gate['passed']
