from pathlib import Path
import subprocess,hashlib,os,shutil
b=Path('/var/lib/waydroid/deploy-backups/20261031-vector-fp-optimization')
p=Path('/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so')
s=subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],check=True,capture_output=True,text=True).stdout
assert 'STOPPED' in s,'Stop the noctis Waydroid session before rollback'
old=b/'libberberis_arm64.so.before';assert hashlib.sha256(old.read_bytes()).hexdigest()=='1206d54df435b85a64c709a1f136f495b27ca7ed1a29c002da715e4c7ac6ec27'
assert hashlib.sha256(p.read_bytes()).hexdigest() in ['1206d54df435b85a64c709a1f136f495b27ca7ed1a29c002da715e4c7ac6ec27', __import__('json').loads((b/'candidate-hashes.json').read_text())['libberberis_arm64.so']]
t=p.with_name(p.name+'.cpu-rollback');assert not t.exists();shutil.copy2(old,t);os.chown(t,0,0);os.replace(t,p);os.sync()
print('Restored original runtime only. Start Waydroid as noctis, then restore saved runtime properties.')
