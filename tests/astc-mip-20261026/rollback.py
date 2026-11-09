from pathlib import Path
import subprocess, json, hashlib, shutil, os

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
old = json.loads((B / 'predeploy.json').read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert 'STOPPED' in subprocess.check_output(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-s'], text=True), 'Stop the noctis Waydroid session first'
p = Path('/var/lib/waydroid/overlay_rw/vendor/lib64/hw/vulkan.radeon.so')
assert sha(p) == old['candidate'], 'Current driver differs; refusing to overwrite'
assert sha(B / 'driver-before.so') == old['driver']
tmp = p.with_name(p.name + '.astc-rollback')
assert not tmp.exists()
shutil.copy2(B / 'driver-before.so', tmp)
os.chown(tmp, 0, 0)
os.replace(tmp, p)
os.sync()
assert sha(p) == old['driver']
print('Restored previous driver; app data and configuration retained')
