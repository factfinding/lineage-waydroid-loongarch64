from pathlib import Path
import subprocess,time,json,statistics,datetime,os,hashlib,re,sys,struct
app='com.miHoYo.ys.bilibili';tag=sys.argv[1];assert tag.isalnum()
b=Path('/home/noctis/backend-performance-20261103')/tag;b.mkdir(parents=True,exist_ok=False)
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args):return subprocess.check_output(a+args,text=True,timeout=10)
def read(p):
 try:return Path(p).read_text()
 except OSError:return ''
pids=[]
for p in Path('/proc').glob('[0-9]*'):
 try:
  if (p/'cmdline').read_bytes().split(b'\0')[0]==app.encode():pids.append(p)
 except OSError:pass
assert len(pids)==1,pids
p=pids[0]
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
selected=[l.removeprefix('RequestedLayerState{').split(' parentId=')[0].rstrip('}') for l in call(['dumpsys','SurfaceFlinger','--list']).splitlines() if 'SurfaceView['+app+'/' in l and '(BLAST)#' in l];assert len(selected)==1,selected
layer=selected[0]
def snap():
 threads={}
 for t in (p/'task').glob('*'):
  s=read(t/'stat')
  if not s:continue
  v=s[s.rfind(')')+2:].split();threads[t.name]={'comm':s[s.find('(')+1:s.rfind(')')],'ticks':int(v[11])+int(v[12]),'minflt':int(v[7]),'majflt':int(v[9]),'wchan':read(t/'wchan').strip(),'schedstat':read(t/'schedstat').strip()}
 clients={}
 for f in (p/'fdinfo').glob('*'):
  s=read(f);m=re.search(r'drm-client-id:\s*(\d+)',s)
  if m:clients[m[1]]=s
 processes={}
 for q in Path('/proc').glob('[0-9]*'):
  st=read(q/'stat')
  if not st:continue
  v=st[st.rfind(')')+2:].split();processes[q.name]={'comm':st[st.find('(')+1:st.rfind(')')],'ticks':int(v[11])+int(v[12]),'start_ticks':int(v[19])}
 return {'time_ns':time.monotonic_ns(),'cache_counters':cache_counters(),'processes':processes,'system_cpu':read('/proc/stat'),'threads':threads,'fdinfo':clients,'pressure':{k:read('/proc/pressure/'+k) for k in ['cpu','memory','io']},'meminfo':read('/proc/meminfo'),'gpu':{k:read('/sys/class/drm/card1/device/'+k) for k in ['gpu_busy_percent','mem_busy_percent','mem_info_vram_used','mem_info_gtt_used']}}
(b/'maps-before.txt').write_text(read(p/'maps'))
record=subprocess.Popen(['perf','record','--clockid','mono','-m','256','-e','cpu-clock','-F','199','-p',p.name,'-o',str(b/'hot.data'),'--','sleep','32'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
time.sleep(.5);assert record.poll() is None,record.communicate()
start=time.monotonic_ns();stop=start+30_000_000_000
perf=subprocess.Popen(['perf','stat','--per-thread','-x',';','-e','{cycles,instructions}','-p',p.name,'--','sleep','30'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
frames=set();raw=[];snapshots=[]
for i in range(31):
 if i:time.sleep(max(0,start/1e9+i-time.monotonic()))
 snapshots.append(snap());s=call(['dumpsys','SurfaceFlinger','--latency',layer]);now=time.monotonic_ns();raw.append({'at':now,'text':s})
 for line in s.splitlines():
  c=line.split()
  if len(c)==3 and all(x.isdigit() for x in c):
   n=int(c[1])
   if start<=n<stop and n<=now and n<9223372036854775807:frames.add(n)
pout,perr=perf.communicate(timeout=10);rout,rerr=record.communicate(timeout=10)
(b/'perf-stat.txt').write_text(perr);(b/'perf-record.txt').write_text(rerr)
assert perf.returncode==0 and record.returncode==0,(perr,rerr)
(b/'maps-after.txt').write_text(read(p/'maps'))
fs=sorted(frames);d=sorted((y-x)/1e6 for x,y in zip(fs,fs[1:]))
r={'tag':tag,'time':datetime.datetime.now().astimezone().isoformat(),'host_pid':p.name,'android_pid':call(['pidof',app]).strip(),'layer':layer,'runtime_sha256':hashlib.sha256((p/'root/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest(),'global_native':call(['getprop','berberis.unified_native']).strip(),'package_native':call(['getprop','berberis.unified_native.'+app]).strip(),'profiling':call(['getprop','berberis.profiling']).strip(),'duration_s':30,'frames':len(fs),'fps':len(fs)/30,'five_second_fps':[sum(start+i*5_000_000_000<=x<start+(i+1)*5_000_000_000 for x in fs)/5 for i in range(6)],'median_frame_ms':statistics.median(d) if d else None,'p95_frame_ms':d[int((len(d)-1)*.95)] if d else None,'start_ns':start,'end_ns':stop,'hz':os.sysconf('SC_CLK_TCK'),'frames_raw':raw,'present_timestamps':fs,'snapshots':snapshots}
(b/'counts.json').write_text(json.dumps(r,indent=2));print(json.dumps({k:v for k,v in r.items() if k not in ['frames_raw','snapshots','present_timestamps']},indent=2))
with (b/'samples.txt').open('w') as f:
 subprocess.run(['perf','script','-i',str(b/'hot.data'),'--ns','-F','comm,tid,time,period,event,ip,sym,dso'],stdout=f,stderr=subprocess.PIPE,check=True)
