from pathlib import Path
import subprocess,json,hashlib,os,shutil
B=Path('/var/lib/waydroid/deploy-backups/20261025-window-close');P=Path('/var/lib/waydroid/overlay_rw/vendor/lib64/hw/hwcomposer.waydroid.so')
assert 'STOPPED' in subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True)
old=json.loads((B/'before.json').read_text())['old_hwc'];new=json.loads((B/'candidate-hashes.json').read_text())['hwcomposer.waydroid.so']
assert hashlib.sha256(P.read_bytes()).hexdigest() in [old,new]
src=B/'hwcomposer-before.so';assert hashlib.sha256(src.read_bytes()).hexdigest()==old
p=P.with_name(P.name+'.rollback');assert not p.exists();shutil.copy2(src,p);os.chown(p,0,0);p.chmod(0o644);os.replace(p,P);os.sync();print('Old HWC restored; runtime, app data and settings preserved')
