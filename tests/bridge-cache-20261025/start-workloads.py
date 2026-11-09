from pathlib import Path
import subprocess
b=Path(__file__).parent;ssh=['ssh','-S','/tmp/codex-bridge-cache.sock','-o','BatchMode=yes','noctis@192.168.5.18']
script='''import pathlib,tarfile,subprocess,hashlib
r=pathlib.Path('/home/noctis/aosp-la64');b=r/'logs/bridge-cache-20261025';c=b/'candidate-bin';c.mkdir(exist_ok=True)
with tarfile.open(b/'candidate.tar.gz') as tar:tar.extractall(c,filter='data')
old=r/'logs/return-cache-20261024/baseline-bin/libberberis_arm64.so'
assert hashlib.sha256(old.read_bytes()).hexdigest()=='c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f'
s=b/'workloads.sh';s.write_text('python3 '+str(r/'lineage-waydroid-loongarch64/scripts/run-berberis-workloads.py')+' --baseline '+str(old)+' --candidate '+str(c/'libberberis_arm64.so')+' --output '+str(b/'workloads')+' --rounds 3 --iterations 2000 --cpu-mask 4\\nresult=$?\\necho $result > '+str(b/'workloads.exit')+'\\nexit $result\\n')
with (b/'workloads.log').open('wb') as f:p=subprocess.Popen(['bash',str(s)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('Workloads PID',p.pid)
'''
subprocess.run(ssh+['python3 -'],input=script.encode(),check=True)
