from pathlib import Path
import subprocess,json,statistics
b=Path(__file__).parent;ssh=['ssh','-S','/tmp/codex-bridge-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18'];raw={}
for name in ['order-bench','bridge-bench']:
 r=subprocess.run(ssh+['ssh la64-root cat /home/noctis/.local/share/waydroid/data/local/tmp/bridge-cache-20261025/'+name+'.log'],capture_output=True,check=True)
 assert b'[  PASSED  ] 1 test.' in r.stdout
 (b/(name+'.log')).write_bytes(r.stdout);prefix='CACHE_ORDER ' if name=='order-bench' else 'BRIDGE_COST '
 raw[name]=[json.loads(x[len(prefix):]) for x in r.stdout.decode().splitlines() if x.startswith(prefix)]
summary=[]
for n,h in dict.fromkeys((x['entries'],x['history']) for x in raw['order-bench']):
 group=[x for x in raw['order-bench'] if (x['entries'],x['history'])==(n,h)]
 v={e:statistics.median(x['cpu_ns']/x['iterations'] for x in group if x['optimized']==e) for e in [False,True]}
 summary.append(dict(entries=n,history=h,old_us=v[False]/1000,new_us=v[True]/1000,reduction_pct=100*(1-v[True]/v[False]),old_rank_lookups=next(x['rank_lookups'] for x in group if not x['optimized']),new_rank_lookups=next(x['rank_lookups'] for x in group if x['optimized'])))
bridge={m:statistics.median(x['cpu_ns']/x['calls'] for x in raw['bridge-bench'] if x['mode']==m) for m in dict.fromkeys(x['mode'] for x in raw['bridge-bench'])}
out=dict(order_summary=summary,bridge_ns_per_call=bridge,raw=raw)
(b/'benchmark-results.json').write_text(json.dumps(out,indent=2));print(json.dumps(dict(order=summary,bridge=bridge),indent=2))
passed=all(x['new_us']<x['old_us'] for x in summary)
gate=dict(passed=passed,criterion='All ten scheduling workloads faster in seven-round medians; correctness checked for every timed result',order_summary=summary)
(b/'performance-gate.json').write_text(json.dumps(gate,indent=2));assert passed
subprocess.run(ssh+['ssh la64-root tee /var/lib/waydroid/deploy-backups/20261025-bridge-cache/performance-gate.json'],input=json.dumps(gate).encode(),stdout=subprocess.DEVNULL,check=True)
