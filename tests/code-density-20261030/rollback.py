from pathlib import Path
import subprocess,hashlib,os,shutil
b=Path('/var/lib/waydroid/deploy-backups/20261030-code-density')
p=Path('/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so')
s=subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],check=True,capture_output=True,text=True).stdout
assert 'STOPPED' in s,'Stop the noctis Waydroid session before rollback'
old=b/'libberberis_arm64.so.before';assert hashlib.sha256(old.read_bytes()).hexdigest()=='cb56a70f26764453d2bf2a4564828c0314a380e5b52156433a0fd127dce8ddd8'
assert hashlib.sha256(p.read_bytes()).hexdigest() in ['cb56a70f26764453d2bf2a4564828c0314a380e5b52156433a0fd127dce8ddd8', __import__('json').loads((b/'candidate-hashes.json').read_text())['libberberis_arm64.so']]
t=p.with_name(p.name+'.cpu-rollback');assert not t.exists();shutil.copy2(old,t);os.chown(t,0,0);os.replace(t,p);os.sync()
print('Restored original runtime only. Start Waydroid as noctis, then restore saved runtime properties.')
