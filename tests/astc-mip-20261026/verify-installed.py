from pathlib import Path
import subprocess, json, hashlib, re

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
D = '/data/local/tmp/astc-isolated-20261026'
A = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
before = json.loads((B / 'predeploy.json').read_text())

def output(args):
    return subprocess.check_output(args, text=True, timeout=45)

sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert output(A + ['getprop', 'sys.boot_completed']).strip() == '1'
assert output(A + ['getenforce']) == before['selinux']
assert Path('/proc/sys/kernel/random/boot_id').read_text() == before['host_boot_id']
assert sorted(output(A + ['pm', 'list', 'packages', '-U']).splitlines()) == sorted(before['packages'].splitlines())
O = Path('/var/lib/waydroid/overlay_rw')
expected = dict(before['overlays'])
expected['vendor/lib64/hw/vulkan.radeon.so'] = before['candidate']
assert {str(p.relative_to(O)): sha(p) for p in O.rglob('*') if p.is_file()} == expected
for n, digest in before['configs'].items():
    assert sha(Path('/var/lib/waydroid') / n) == digest, n
assert output(A + ['sha256sum', '/vendor/lib64/hw/vulkan.radeon.so']).split()[0] == before['candidate']
properties = output(A + ['getprop'])
def selected(s):
    return {m[1]: m[2] for line in s.splitlines() if (m := re.match(r'\[([^]]+)\]: \[(.*)\]', line)) and (m[1].startswith(('berberis.', 'ro.waydroid.', 'persist.waydroid.')) or 'verity' in m[1])}
assert selected(properties) == selected(before['properties'])
results = []
for arch in ['la64', 'arm64']:
    runner = [] if arch == 'la64' else ['/system/bin/berberis_program_runner_arm64']
    for texture in [0, 5, 6, 7]:
        r = subprocess.run(A + ['env', 'ORACLE_TEXEL_FETCH=1', 'ORACLE_COPY_CHECK=1'] + runner + [D + '/render-' + arch, str(texture), '0', '1', '3', f'{D}/results/installed-{arch}-{texture}'], capture_output=True, text=True, timeout=60)
        results.append(dict(arch=arch, texture=texture, rc=r.returncode, stdout=r.stdout, stderr=r.stderr))
        (B / 'installed-tests.json').write_text(json.dumps(results, indent=2))
        print(arch, texture, r.returncode, flush=True)
        assert r.returncode == 0 and 'PASS total_errors=0' in r.stdout
(B / 'installed-state.json').write_text(json.dumps({'driver': before['candidate'], 'packages': len(before['packages'].splitlines()), 'properties': selected(properties), 'configs_unchanged': True, 'overlays': 'one driver replaced', 'selinux': before['selinux'], 'host_boot_id': before['host_boot_id'], 'tests': len(results)}, indent=2))
print('Installed verification passed', flush=True)
