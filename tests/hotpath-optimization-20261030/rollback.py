from pathlib import Path
import subprocess,hashlib,os,shutil
b=Path('/var/lib/waydroid/deploy-backups/20261030-hotpath-optimization')
p=Path('/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so')
s=subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],check=True,capture_output=True,text=True).stdout
assert 'STOPPED' in s,'Stop the noctis Waydroid session before rollback'
old=b/'libberberis_arm64.so.before';assert hashlib.sha256(old.read_bytes()).hexdigest()=='321007815a8b2ceb000eade5c68376f85e3f5f27bb47a1ead05ca64944e6be8b'
assert hashlib.sha256(p.read_bytes()).hexdigest() in ['321007815a8b2ceb000eade5c68376f85e3f5f27bb47a1ead05ca64944e6be8b', __import__('json').loads((b/'candidate-hashes.json').read_text())['libberberis_arm64.so']]
t=p.with_name(p.name+'.cpu-rollback');assert not t.exists();shutil.copy2(old,t);os.chown(t,0,0);os.replace(t,p);os.sync()
print('Restored original runtime only. Start Waydroid as noctis, then restore saved runtime properties.')
