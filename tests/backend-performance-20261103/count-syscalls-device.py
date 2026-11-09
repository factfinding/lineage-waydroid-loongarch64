from pathlib import Path
import subprocess,json,resource,time
b=Path('/home/noctis/backend-performance-20261103/focused1')
meta=json.loads((b/'counts.json').read_text());pid=meta['host_pid']
assert Path('/proc/'+pid+'/cmdline').read_bytes().split(b'\0')[0]==b'com.miHoYo.ys.bilibili'
tids=[str(t['tid']) for t in meta['threads'] if t['comm'] in ['UnityMain','UnityGfxDeviceW','UnityMultiRende']]
for tid in tids:assert Path('/proc/'+pid+'/task/'+tid).exists()
cmd=['perf','stat','--no-inherit','--per-thread','-x',';','-t',','.join(tids),'-e','syscalls:sys_enter_rt_sigprocmask,syscalls:sys_enter_futex,syscalls:sys_enter_ioctl','--','sleep','10']
start=time.monotonic();r=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
(b/'syscalls.txt').write_text(r.stderr);(b/'syscalls.json').write_text(json.dumps(dict(cmd=cmd,exit=r.returncode,elapsed=time.monotonic()-start,child_cpu=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime),indent=2))
print(r.stderr);assert r.returncode==0
