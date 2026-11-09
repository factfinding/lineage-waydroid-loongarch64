from pathlib import Path
import subprocess, json, hashlib, os

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
O = Path('/var/lib/waydroid/overlay_rw')
old = json.loads((B / 'predeploy.json').read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert 'STOPPED' in subprocess.check_output(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-s'], text=True)
assert (B / 'backup-downloaded.json').exists() and (B / 'rollback.py').exists()
for name, digest in json.loads((B / 'backup-sha256.json').read_text()).items():
    assert sha(B / name) == digest
assert {str(p.relative_to(O)): sha(p) for p in O.rglob('*') if p.is_file()} == old['overlays']
assert sha(B / 'candidate-stripped.so') == old['candidate']
target = O / 'vendor/lib64/hw/vulkan.radeon.so'
tmp = target.with_name(target.name + '.astc-new')
with tmp.open('xb') as f:
    f.write((B / 'candidate-stripped.so').read_bytes())
    f.flush()
    os.fsync(f.fileno())
os.chown(tmp, 0, 0)
tmp.chmod(0o644)
os.replace(tmp, target)
os.sync()
(B / 'deployed.json').write_text(json.dumps({'before': old['driver'], 'after': sha(target)}, indent=2))
print((B / 'deployed.json').read_text())
