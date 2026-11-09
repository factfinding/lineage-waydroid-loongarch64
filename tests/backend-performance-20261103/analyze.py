from pathlib import Path
import json,sys,re,collections,bisect,statistics
b=Path(__file__).resolve().parent/'evidence'/sys.argv[1];d=json.loads((b/'counts.json').read_text());
if not d['frames']:
 fs=sorted({int(c[2]) for r in d['frames_raw'] for l in r['text'].splitlines() if len(c:=l.split())==3 and c[2].isdigit() and d['start_ns']<=int(c[2])<d['end_ns'] and int(c[2])<=r['at']});assert fs
 d.update(frames=len(fs),fps=len(fs)/30,frame_metric='frame_ready',five_second_fps=[sum(d['start_ns']+i*5_000_000_000<=x<d['start_ns']+(i+1)*5_000_000_000 for x in fs)/5 for i in range(6)])
 ds=sorted((y-x)/1e6 for x,y in zip(fs,fs[1:]));d.update(median_frame_ms=statistics.median(ds),p95_frame_ms=ds[int((len(ds)-1)*.95)])
else:d['frame_metric']='actual_present'
first,last=d['snapshots'][0],d['snapshots'][-1];duration=(last['time_ns']-first['time_ns'])/1e9
threads=[]
for tid,t in first['threads'].items():
 if tid not in last['threads']:continue
 v=last['threads'][tid];cpu=(v['ticks']-t['ticks'])/d['hz'];ss=list(map(int,t['schedstat'].split()));ee=list(map(int,v['schedstat'].split()));threads.append({'tid':int(tid),'comm':v['comm'],'cpu_s':cpu,'cpu_pct_one_core':100*cpu/duration,'cpu_ms_per_frame':1000*cpu/d['frames'],'runnable_wait_s':(ee[1]-ss[1])/1e9,'sleep_or_other_s':max(0,duration-(ee[0]-ss[0]+ee[1]-ss[1])/1e9),'major_faults':v['majflt']-t['majflt']})
threads.sort(key=lambda t:-t['cpu_s'])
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
engines={}
for client,s in last['fdinfo'].items():
 if client not in first['fdinfo']:continue
 parse=lambda s:{k:int(v) for k,v in re.findall(r'drm-engine-(\S+):\s*(\d+) ns',s)}
 before=parse(first['fdinfo'][client]);after=parse(s)
 for k,v in after.items():
  if k in before:engines[client+'/'+k]={'busy_s':(v-before[k])/1e9,'ms_per_frame':(v-before[k])/1e6/d['frames']}
perf={}
for l in (b/'perf-stat.txt').read_text().splitlines():
 c=l.split(';')
 if len(c)>5 and c[1].isdigit() and c[3] in ['instructions','cycles']:perf.setdefault(c[0],{})[c[3]]=int(c[1]);perf[c[0]]['running_pct']=c[5]
r={k:d[k] for k in ['tag','time','frame_metric','fps','frames','five_second_fps','median_frame_ms','p95_frame_ms','runtime_sha256','global_native','package_native','profiling','host_pid','start_ns','end_ns']};r.update(threads=threads,parse_failures=len(bad),cpu_s=sum(t['cpu_s'] for t in threads),gpu_busy_mean=statistics.mean(int(x['gpu']['gpu_busy_percent']) for x in d['snapshots']),gpu_engines=engines,total_host_instructions=sum(x.get('instructions',0) for x in perf.values()),perf=perf)
r['cache_counters_before']=first.get('cache_counters',{});r['cache_counters_after']=last.get('cache_counters',{})
processes=[]
for pid,t in first.get('processes',{}).items():
 v=last.get('processes',{}).get(pid)
 if v and t['start_ticks']==v['start_ticks']:processes.append({'pid':pid,'comm':v['comm'],'cpu_s':(v['ticks']-t['ticks'])/d['hz']})
r['host_processes']=sorted(processes,key=lambda x:-x['cpu_s'])[:15]
r['host_instructions_per_frame']=r['total_host_instructions']/d['frames'];(b/'summary.json').write_text(json.dumps(r,indent=2))
print(json.dumps({k:v for k,v in r.items() if k not in ['threads','perf']},indent=2))
for t in threads[:6]:print(json.dumps(t,ensure_ascii=False)[:3200])
