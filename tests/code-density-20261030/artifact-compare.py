from pathlib import Path
import subprocess,os,struct,json,time
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/code-density-20261030');g='/data/local/tmp/code-density-20261030/'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
os.sched_setaffinity(0,{2});os.nice(10)
pids=[]
for p in Path('/proc').glob('[0-9]*'):
 try:
  if (p/'cmdline').read_bytes().split(b'\0')[0]==b'com.miHoYo.ys.bilibili':pids.append(p)
 except OSError:pass
assert len(pids)==1
paths=set(l.split(None,5)[5] for l in (pids[0]/'maps').read_text().splitlines() if len(l.split(None,5))==6 and '/lib/arm64/' in l)
sources=[p for p in sorted(paths) if Path(p).name in ['libcrypto_1_1.so','libcustom_rules.so','libtelemetry.so','libTencentGME.so']]
assert len(sources)==4
rows=[]
for source in sources:
 for tag in ['baseline','candidate3']:
  store=b/(tag+'-aot-'+Path(source).name);store.mkdir(mode=0o700,exist_ok=False)
  start=time.monotonic();r=subprocess.run(a+['LD_LIBRARY_PATH='+g+tag,g+tag+'/berberis_aot','compile',source,g+store.name],capture_output=True,text=True,timeout=120)
  (b/(store.name+'.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
  artifacts=list(store.glob('*.aot'));assert len(artifacts)==1,[str(x) for x in store.iterdir()]
  with artifacts[0].open('rb') as f:
   h=struct.unpack('<8Q32s32s32s',f.read(160));f.seek(h[2]);units=list(struct.iter_unpack('<6Q8I32s',f.read(h[3]*112)))
  rows.append({'source':Path(source).name,'tag':tag,'compile_wall_s':time.monotonic()-start,'units':h[3],'guest_bytes':sum(u[7] for u in units),'code_bytes':sum(u[9] for u in units),'artifact':str(artifacts[0]),'file_bytes':h[1]})
  print(rows[-1],flush=True)
summary={}
for source in sources:
 name=Path(source).name;x,y=[r for r in rows if r['source']==name];assert x['units']==y['units'] and x['guest_bytes']==y['guest_bytes']
 summary[name]={'baseline_code_bytes':x['code_bytes'],'candidate_code_bytes':y['code_bytes'],'percent':(y['code_bytes']/x['code_bytes']-1)*100,'units':x['units']}
(b/'artifact-comparison.json').write_text(json.dumps({'rows':rows,'summary':summary},indent=2));print(json.dumps(summary,indent=2))
