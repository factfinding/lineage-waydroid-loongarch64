from pathlib import Path
import subprocess,json,statistics
b=Path(__file__).parent;ssh=['ssh','-S','/tmp/codex-bridge-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18'];r={}
for label in ['old','new']:
 r[label]={}
 for i in range(3):
  n='bridge-'+label+'-'+str(i)+'.log'
  v=subprocess.check_output(ssh+['ssh la64-root cat /home/noctis/.local/share/waydroid/data/local/tmp/native-bridge-20261025/'+n]).decode();(b/n).write_text(v)
  for line in v.splitlines():
   if line.startswith('BRIDGE_COST '):
    x=json.loads(line[12:]);r[label].setdefault(x['mode'],[]).append(x['cpu_ns']/x['calls'])
summary={m:{label:statistics.median(r[label][m]) for label in r} for m in r['old']}
for m,d in summary.items():d['percent_change']=(d['new']/d['old']-1)*100
print(json.dumps(summary,indent=2));(b/'benchmark-results.json').write_text(json.dumps({'raw':r,'summary':summary},indent=2))
gate={'passed':summary['wrapped-sixteen']['percent_change'] < -5 and summary['wrapped-one']['percent_change'] < 3,'summary':summary}
(b/'performance-gate.json').write_text(json.dumps(gate,indent=2))
script="import pathlib; pathlib.Path('/var/lib/waydroid/deploy-backups/20261025-native-bridge/performance-gate.json').write_text("+repr(json.dumps(gate))+ ")"
subprocess.run(ssh+['ssh la64-root python3 -'],input=script.encode(),check=True)
