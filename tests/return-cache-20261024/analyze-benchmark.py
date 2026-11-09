from pathlib import Path
import subprocess,json,statistics
b=Path(__file__).parent
r=subprocess.run(['ssh','-S','/tmp/codex-return-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18','ssh la64-root cat /home/noctis/.local/share/waydroid/data/local/tmp/return-cache-20261024/return-bench.log'],capture_output=True,check=True)
assert b'[  PASSED  ] 1 test.' in r.stdout
(b/'return-bench.log').write_bytes(r.stdout)
a=[json.loads(x[13:]) for x in r.stdout.decode().splitlines() if x.startswith('RETURN_BENCH ')];out=[]
for key in dict.fromkeys((x['sites'],x['spacing'],x['indirect']) for x in a):
 group=[x for x in a if (x['sites'],x['spacing'],x['indirect'])==key]
 d={e:statistics.median(x['cpu_ns']/x['calls'] for x in group if x['enabled']==e) for e in [False,True]}
 paired=[]
 for round in sorted(set(x['round'] for x in group)):
  v={x['enabled']:x['cpu_ns']/x['calls'] for x in group if x['round']==round};paired.append(100*(1-v[True]/v[False]))
 out.append(dict(sites=key[0],spacing=key[1],indirect=key[2],off_ns=d[False],on_ns=d[True],reduction_pct=100*(1-d[True]/d[False]),paired_reductions_pct=paired))
print(json.dumps(out,indent=2));(b/'benchmark-results.json').write_text(json.dumps(dict(raw=a,summary=out),indent=2))
