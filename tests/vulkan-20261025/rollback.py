from pathlib import Path
import hashlib,subprocess,json,os
B=Path('/var/lib/waydroid/deploy-backups/20261025-vulkan');p=Path('/var/lib/waydroid/overlay_rw/vendor/lib64/hw/vulkan.radeon.so')
assert 'STOPPED' in subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True),'Stop the Waydroid session before rollback'
if p.exists():
 assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads((B/'candidate-hashes.json').read_text())['vulkan.radeon.so'],'Driver changed since this deployment; refuse to remove it'
 p.unlink();os.sync()
print('Removed only this deployment\'s new Radeon driver. App data, settings, other overlays unchanged.')
