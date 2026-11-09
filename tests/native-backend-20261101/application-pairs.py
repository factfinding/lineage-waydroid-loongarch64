from pathlib import Path
import subprocess,json,time,statistics,hashlib
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args,timeout=30,check=True):
 r=subprocess.run(a+args,capture_output=True,text=True,timeout=timeout)
 if check:assert r.returncode==0,(args,r.stderr)
 return r
assert (b/'applications-candidate.exit').read_text().strip()=='0'
plan=json.loads((b/'app-acceptance-candidate.json').read_text());assert call(['sha256sum','/system/lib64/libberberis_arm64.so']).stdout.split()[0]==plan['sha256']
apps={x['package']:x['launcher'] for x in json.loads((b/'application-inventory.json').read_text())['apps']}
selected=['com.example.dav1dprobe','com.antutu.benchmark.full.lite','com.android.chrome','tv.danmaku.bili','com.miHoYo.ys.bilibili']
saved=call(['getprop','berberis.profiling']).stdout.strip();rows=[]
try:
 call(['setprop','berberis.profiling',''])
 for package in selected:
  key='berberis.unified_native.'+package;prior=call(['getprop',key]).stdout.strip()
  try:
   # First pair warms both profiles; two interleaved measured pairs follow.
   for trial in range(3):
    for mode in ([0,1] if trial%2==0 else [1,0]):
     call(['setprop',key,str(mode)]);call(['am','force-stop',package]);started=time.monotonic()
     row={'package':package,'trial':trial,'native':mode}
     try:
      r=call(['am','start','-W','-n',apps[package]],timeout=30,check=False);row['output']=r.stdout+r.stderr
     except subprocess.TimeoutExpired:row['timeout']=True;row['output']=''
     row['elapsed_ms']=(time.monotonic()-started)*1000
     import re
     row['startup_ms']={k:int(v) for k,v in re.findall(r'^(ThisTime|TotalTime|WaitTime): (\d+)',row['output'],re.M)}
     time.sleep(2);row['pids']=call(['pidof',package],check=False).stdout.split();rows.append(row)
     call(['am','force-stop',package],check=False)
     (b/'applications-pairs.json').write_text(json.dumps({'candidate':plan,'rows':rows},indent=2));print(json.dumps({k:v for k,v in row.items() if k!='output'}),flush=True)
  finally:call(['setprop',key,prior]);call(['am','force-stop',package],check=False)
finally:call(['setprop','berberis.profiling',saved])
(b/'applications-pairs.exit').write_text('0')
