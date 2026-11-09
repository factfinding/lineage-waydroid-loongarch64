from pathlib import Path
import json,sys,re,collections,bisect
b=Path(__file__).resolve().parent/'evidence'/sys.argv[1];d=json.loads((b/'counts.json').read_text());threads=d['threads']
for t in threads:t['tid']=int(t['tid'])
# Symbols from the exact native82 build, executable range checked below.
syms=[]
symbol_path=b.parent/('runtime-symbols-'+d['runtime_sha256']+'.txt')
if not symbol_path.exists():
 assert d['runtime_sha256']=='ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb'
 symbol_path=b.parent/'runtime-symbols.txt'
for l in symbol_path.read_text().splitlines():
 m=re.match(r'([0-9a-f]+) ([0-9a-f]+) ([tTwW]) (.*)',l)
 if m:syms.append((int(m[1],16),int(m[2],16),m[4]))
syms.sort();starts=[x[0] for x in syms];maps=[]
for l in (b/'maps-after.txt').read_text().splitlines():
 c=l.split(None,5);a,z=[int(x,16) for x in c[0].split('-')];maps.append((a,z,int(c[2],16),c[5] if len(c)>5 else '',c[1]))
base=next(a for a,z,o,n,p in maps if n=='/system/lib64/libberberis_arm64.so' and o==0)
pat=re.compile(r'^\s*(.*?)\s+(\d+)\s+(\d+\.\d+):\s+(\d+)\s+(\S+):\s+([0-9a-f]+)\s+(.*?)\s+\(([/\[].*)\)$');rows=[];bad=[]
for l in (b/'samples.txt').read_text().splitlines():
 if not l.strip():continue
 m=pat.match(l)
 if not m:bad.append(l);continue
 comm,tid,ts,period,event,ip,sym,dso=m.groups();sec,frac=ts.split('.');ns=int(sec)*10**9+int(frac.ljust(9,'0'));ip=int(ip,16)
 if not d['start_ns']<=ns<d['end_ns']:continue
 if 'libberberis_arm64.so' in dso:
  off=ip-base;i=bisect.bisect_right(starts,off)-1
  if i>=0 and off<syms[i][0]+syms[i][1]:sym=syms[i][2]
 rows.append({'comm':comm,'tid':int(tid),'time_ns':ns,'period':int(period),'event':event,'ip':ip,'sym':sym,'dso':dso})
(b/'samples.json').write_text(json.dumps(rows));(b/'unparsed.txt').write_text('\n'.join(bad))
for t in threads:
 rr=[r for r in rows if r['tid']==t['tid']];c=collections.Counter(r['dso'] for r in rr);tot=len(rr);t['samples']=tot;t['dsos']=[{'dso':k,'samples':v,'pct':v*100/tot} for k,v in c.most_common()];t['runtime_symbols']=collections.Counter(r['sym'] for r in rr if 'libberberis_arm64.so' in r['dso']).most_common(15)

r={k:d[k] for k in ('tag','time','fps','frames','five_second_fps','runtime_sha256','host_pid','host_processes','perf_and_measurement_child_cpu_s','record_elapsed_s','cache_before','cache_after')}
r.update(threads=threads,parse_failures=len(bad),sample_count=len(rows))
(b/'summary.json').write_text(json.dumps(r,indent=2))
print(json.dumps({k:v for k,v in r.items() if k!='threads'},indent=2))
for t in threads[:8]: print(json.dumps(t,ensure_ascii=False)[:4000])
