from pathlib import Path
import subprocess,json,resource,time
b=Path('/home/noctis/backend-optimize-20261103')
processes=[]
for p in Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  if (p/'cmdline').read_bytes().split(b'\0')[0]==b'com.miHoYo.ys.bilibili':processes.append(p)
 except OSError:pass
assert len(processes)==1,processes
p=processes[0];threads={}
for t in (p/'task').iterdir():
 try:
  name=(t/'comm').read_text().strip()
  if name in ['UnityMain','UnityGfxDeviceW','UnityMultiRende']:threads[t.name]=name
 except OSError:pass
recent={'38419': 'UnityMain', '39215': 'UnityGfxDeviceW', '39216': 'UnityMultiRende'}
assert all(threads.get(t)==n for t,n in recent.items()),(threads,recent)
threads=recent
assert len(threads)==3,threads
cmd=['perf','stat','--no-inherit','--per-thread','-x',';','-t',','.join(threads),'-e','syscalls:sys_enter_rt_sigprocmask,syscalls:sys_enter_futex,syscalls:sys_enter_ioctl','--','sleep','10']
start=time.monotonic();r=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
(b/'syscalls-after.txt').write_text(r.stderr)
(b/'syscalls-after.json').write_text(json.dumps(dict(cmd=cmd,host_pid=p.name,threads=threads,exit=r.returncode,elapsed=time.monotonic()-start,child_cpu=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime),indent=2))
print(r.stderr);assert r.returncode==0
