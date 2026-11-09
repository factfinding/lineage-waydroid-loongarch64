from pathlib import Path
import subprocess, json, hashlib, shutil, tarfile

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
O = Path('/var/lib/waydroid/overlay_rw')
A = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def output(args):
    return subprocess.check_output(args, text=True, timeout=45)

matrix = json.loads((B / 'matrix.json').read_text())
assert len(matrix) == 64
for r in matrix:
    expected = 3 if r['driver'] == 'baseline' and r['texture'] in [6, 7] else 0
    assert r['rc'] == expected
extra = json.loads((B / 'extra.json').read_text())
assert len(extra) == 44 and all(r['rc'] == 0 for r in extra)
assert not (B / 'offline-overlays.tar.gz').exists()
driver = O / 'vendor/lib64/hw/vulkan.radeon.so'
assert sha(driver) == '84b759d96031412f9da6e583ff4859185c7ea9a3f1f472f60cf6a98f08110192'
before = {
    'packages': output(A + ['pm', 'list', 'packages', '-U']),
    'properties': output(A + ['getprop']),
    'selinux': output(A + ['getenforce']),
    'host_boot_id': Path('/proc/sys/kernel/random/boot_id').read_text(),
    'overlays': {str(p.relative_to(O)): sha(p) for p in O.rglob('*') if p.is_file()},
    'configs': {n: sha(Path('/var/lib/waydroid') / n) for n in ['waydroid.cfg', 'waydroid_base.prop', 'waydroid.prop']},
    'driver': sha(driver),
    'candidate': sha(B / 'candidate-stripped.so'),
}
(B / 'predeploy.json').write_text(json.dumps(before, indent=2))
(B / 'crash-predeploy.txt').write_text(output(A + ['logcat', '-b', 'crash', '-d', '-v', 'threadtime']))
subprocess.run(['runuser', '-u', 'noctis', '--', 'env', 'XDG_RUNTIME_DIR=/run/user/1000', 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus', 'waydroid', 'session', 'stop'], check=True, timeout=60)
assert 'STOPPED' in output(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-s'])
shutil.copy2(driver, B / 'driver-before.so')
subprocess.run(['tar', '--xattrs', '--acls', '--numeric-owner', '-czf', str(B / 'offline-overlays.tar.gz'), '-C', '/var/lib/waydroid', 'overlay_rw', 'waydroid.cfg', 'waydroid_base.prop', 'waydroid.prop'], check=True)
with tarfile.open(B / 'offline-overlays.tar.gz') as archive:
    for member in archive:
        if member.isfile():
            with archive.extractfile(member) as f:
                while f.read(1048576):
                    pass
hashes = {n: sha(B / n) for n in ['offline-overlays.tar.gz', 'driver-before.so', 'predeploy.json']}
(B / 'backup-sha256.json').write_text(json.dumps(hashes, indent=2))
print(json.dumps(hashes), flush=True)
