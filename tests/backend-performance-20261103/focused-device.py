from pathlib import Path
import subprocess,time,json,statistics,datetime,hashlib,os,struct,sys,resource
tag=sys.argv[1];assert tag.isalnum()
b=Path('/home/noctis/backend-performance-20261103')/tag;b.mkdir(exist_ok=False)
app='com.miHoYo.ys.bilibili'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args):return subprocess.run(a+args,capture_output=True,text=True,check=True,timeout=5).stdout
layers=call(['dumpsys','SurfaceFlinger','--list'])
selected=[l.removeprefix('RequestedLayerState{').split(' parentId=')[0].rstrip('}') for l in layers.splitlines() if 'SurfaceView['+app+'/' in l and '(BLAST)#' in l]
assert len(selected)==1,selected
layer=selected[0];pid=call(['pidof',app]).strip()
p=next(q for q in Path('/proc').glob('[0-9]*') if (q/'cmdline').exists() and (q/'cmdline').read_bytes().split(b'\0')[0]==app.encode())
def process_ticks():
 rows={}
 for q in Path('/proc').glob('[0-9]*'):
  try:
   st=(q/'stat').read_text();v=st[st.rfind(')')+2:].split();rows[q.name]={'comm':st[st.find('(')+1:st.rfind(')')],'ticks':int(v[11])+int(v[12]),'start':int(v[19])}
  except OSError:pass
 return rows
runtime_sha=hashlib.sha256((p/'root/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest()
def cache_counters():
 if runtime_sha!='6091811c63780f8d21c666826a4803b7b9b9032aa77562cbe88e2a36ce72afdb':return {}
 # Exact native83b ELF symbols and DWARF offsets, not inferred across builds.
 lines=(p/'maps').read_text().splitlines();base=int(next(l for l in lines if l.endswith('/system/lib64/libberberis_arm64.so') and int(l.split()[2],16)==0).split('-')[0],16)
 fd=os.open(p/'mem',os.O_RDONLY)
 try:
  q=lambda addr:struct.unpack('<Q',os.pread(fd,8,addr))[0]
  cache=q(base+0x295d70)
  if not cache:return {}
  impl=q(cache);assert impl and q(impl)==cache
  values=struct.unpack('<3Q',os.pread(fd,24,impl+0x42f08));assert values[2]<=8*1024*1024
  assert q(base+0x295d70)==cache and q(cache)==impl
  return dict(zip(['parses','reuses','bytes'],values))
 finally:os.close(fd)
def thread_ticks():
 rows={}
 for q in (p/'task').glob('*'):
  try:
   st=(q/'stat').read_text();v=st[st.rfind(')')+2:].split();rows[q.name]={'comm':st[st.find('(')+1:st.rfind(')')],'ticks':int(v[11])+int(v[12]),'user':int(v[11]),'system':int(v[12]),'start':int(v[19]),'schedstat':(q/'schedstat').read_text()}
  except OSError:pass
 return rows
cache_before=cache_counters();threads_before=thread_ticks()
(b/'maps-before.txt').write_text((p/'maps').read_text())
selection_before=thread_ticks();time.sleep(2);selection_after=thread_ticks()
ranked=sorted([dict(tid=tid,comm=v['comm'],delta=v['ticks']-selection_before[tid]['ticks']) for tid,v in selection_after.items() if tid in selection_before],key=lambda x:-x['delta'])
selected=ranked[:12]
cmd=['perf','record','--no-buildid','--no-buildid-cache','--no-inherit','--clockid','mono','-m','64','-e','cpu-clock:u','-F','49','-t',','.join(x['tid'] for x in selected),'-o',str(b/'hot.data'),'--','sleep','32']
usage_before=resource.getrusage(resource.RUSAGE_CHILDREN);record_started=time.monotonic()
record=subprocess.Popen(cmd,stdout=(b/'record.stdout').open('w'),stderr=(b/'perf-record.txt').open('w'))
time.sleep(.5);assert record.poll() is None
cache_before=cache_counters();threads_before=thread_ticks()
before=process_ticks()
start=time.monotonic_ns();stop=start+30_000_000_000;frames=set();ready=set();raw=[];errors=[]
for i in range(31):
 if i:time.sleep(max(0,start/1e9+i-time.monotonic()))
 try:s=call(['dumpsys','SurfaceFlinger','--latency',layer])
 except Exception as e:errors.append(str(e));continue
 now=time.monotonic_ns();raw.append({'at':now,'text':s})
 for line in s.splitlines():
  c=line.split()
  if len(c)==3:
   for col,destination in [(1,frames),(2,ready)]:
    if c[col].isdigit():
     n=int(c[col])
     if start<=n<stop and n<=now and n<9223372036854775807:destination.add(n)
cache_after=cache_counters();threads_after=thread_ticks();after=process_ticks();host_processes=sorted([{'pid':pid,'comm':v['comm'],'cpu_s':(v['ticks']-before[pid]['ticks'])/os.sysconf('SC_CLK_TCK')} for pid,v in after.items() if pid in before and v['start']==before[pid]['start']],key=lambda x:-x['cpu_s'])[:15]
metric='actual_present' if frames else 'frame_ready';fs=sorted(frames or ready);d=[(b-a)/1e6 for a,b in zip(fs,fs[1:])];sd=sorted(d)
out={'host_processes':host_processes,'metric':metric,'ready_frames':len(ready),'time':datetime.datetime.now().astimezone().isoformat(),'pid':pid,'pid_after':call(['pidof',app]).strip(),'layer':layer,'runtime_sha256':hashlib.sha256(Path('/var/lib/waydroid/rootfs/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest(),'duration_s':30,'frames':len(fs),'fps':len(fs)/30,'five_second_fps':[sum(start+i*5_000_000_000<=x<start+(i+1)*5_000_000_000 for x in fs)/5 for i in range(6)],'median_frame_ms':statistics.median(d) if d else None,'p95_frame_ms':sd[int((len(sd)-1)*.95)] if sd else None,'errors':errors,'start_ns':start,'end_ns':stop,'present_timestamps':fs,'raw':raw}
out.update(cache_before=cache_before,cache_after=cache_after,threads=sorted([{'tid':tid,'comm':v['comm'],'cpu_s':(v['ticks']-threads_before[tid]['ticks'])/os.sysconf('SC_CLK_TCK')} for tid,v in threads_after.items() if tid in threads_before],key=lambda x:-x['cpu_s'])[:12])
rc=record.wait(timeout=15);usage_after=resource.getrusage(resource.RUSAGE_CHILDREN)
assert rc==0,rc
(b/'maps-after.txt').write_text((p/'maps').read_text())
out.update(tag=tag,host_pid=p.name,selected=selected,record_command=cmd,perf_and_measurement_child_cpu_s=usage_after.ru_utime+usage_after.ru_stime-usage_before.ru_utime-usage_before.ru_stime,record_elapsed_s=time.monotonic()-record_started,threads_before=threads_before,threads_after=threads_after)
(b/'counts.json').write_text(json.dumps(out,indent=2))
with (b/'samples.txt').open('w') as f:
 subprocess.run(['perf','script','-i',str(b/'hot.data'),'--ns','-F','comm,tid,time,period,event,ip,sym,dso'],stdout=f,stderr=(b/'script.stderr').open('w'),check=True,timeout=90)
print(json.dumps({k:v for k,v in out.items() if k not in ('raw','present_timestamps','threads_before','threads_after')},indent=2))
