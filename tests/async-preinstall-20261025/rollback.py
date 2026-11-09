#!/usr/bin/env python3
"""Restore the pre-async-preinstall library; never touch app data or caches."""
import pathlib,subprocess,json,hashlib,os,shutil
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261025-async-preinstall');P=pathlib.Path('/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so');name='system/lib64/libberberis_arm64.so'
s=subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],capture_output=True,text=True,check=True).stdout;assert 'STOPPED' in s
old=json.loads((B/'before.json').read_text())['files'][name];new=json.loads((B/'deployed.json').read_text())['sha256'];assert hashlib.sha256(P.read_bytes()).hexdigest() in [old,new]
src=B/'files'/name;assert hashlib.sha256(src.read_bytes()).hexdigest()==old
tmp=P.with_name(P.name+'.async-preinstall-rollback');assert not tmp.exists();shutil.copy2(src,tmp);os.chown(tmp,0,0);tmp.chmod(0o644);os.replace(tmp,P);os.sync()
print('Restored',old,'; applications, data, caches, services and backups preserved')
