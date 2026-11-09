from pathlib import Path
import subprocess,time,json,resource
b=Path('/home/noctis/backend-performance-20261103/focused1')
meta=json.loads((b/'counts.json').read_text());tids=[str(t['tid']) for t in meta['threads'] if t['comm'] in ['UnityGfxDeviceW','UnityMultiRende']]
cmd=['perf','record','--no-buildid','--no-buildid-cache','--no-inherit','-R','-c','8192','-e','syscalls:sys_enter_rt_sigprocmask','--call-graph','fp','-t',','.join(tids),'-o',str(b/'masks.data'),'--','sleep','5']
r=subprocess.run(cmd,capture_output=True,text=True,timeout=30);(b/'masks-record.txt').write_text(r.stderr);assert r.returncode==0,r.stderr
with (b/'masks.txt').open('w') as f:subprocess.run(['perf','script','-i',str(b/'masks.data'),'--ns'],stdout=f,stderr=subprocess.PIPE,check=True,timeout=30)
print((b/'masks.txt').read_text()[:5000])
