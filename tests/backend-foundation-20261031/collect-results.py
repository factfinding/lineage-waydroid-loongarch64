from remote import *
import json,statistics
name=sys.argv[1]
e=BASE/'evidence';e.mkdir(exist_ok=True)
for mode in sys.argv[2:]:
 p='/home/noctis/.local/share/waydroid/data/local/tmp/backend-foundation-20261031/'+name+'-'+mode
 for suffix in ['.log','.exit']:
  out=subprocess.check_output(SSH+['ssh la64-root cat '+p+suffix])
  (e/(name+'-'+mode+suffix)).write_bytes(out)
 if mode=='hotbench':
  rows=[json.loads(l[len('HOTPATH_COST '):]) for l in (e/(name+'-'+mode+'.log')).read_text().splitlines() if l.startswith('HOTPATH_COST ')]
  stats={}
  for fixture in sorted(set(r['fixture'] for r in rows)):
   rs=[r for r in rows if r['fixture']==fixture]
   stats[str(fixture)]={'rounds':len(rs),'calls_per_round':rs[0]['calls'],'instructions_per_call':statistics.median(r['instructions']/r['calls'] for r in rs),'cpu_ns_per_call':statistics.median(r['cpu_ns']/r['calls'] for r in rs),'code_bytes':rs[0]['bytes']}
  (e/(name+'-hotbench.json')).write_text(json.dumps({'summary':stats,'rows':rows},indent=2))
  print(json.dumps(stats,indent=2))
 else: print(name,mode,(e/(name+'-'+mode+'.exit')).read_text())
