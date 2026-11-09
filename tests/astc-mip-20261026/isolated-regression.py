from pathlib import Path
import subprocess, json, hashlib

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
D = '/data/local/tmp/astc-isolated-20261026'
A = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

def run(args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=60, **kwargs)

def android(*args):
    r = run(A + list(args))
    r.check_returncode()
    return r.stdout

android('mkdir', '-p', D, D + '/results')
installed_before = android('sha256sum', '/vendor/lib64/hw/vulkan.radeon.so')
(B / 'kernel-before.txt').write_text(run(['dmesg']).stdout)
for tag in ['baseline', 'candidate']:
    android('sh', '-c', 'mkdir -p "$1" && cp -a /vendor/lib64/hw/. "$1/"', 'sh', D + '/' + tag)
for name in ['render-la64', 'render-arm64', 'isolated', 'baseline-stripped.so', 'candidate-stripped.so']:
    dest = D + '/' + name
    if name.endswith('-stripped.so'):
        dest = D + '/' + name.split('-')[0] + '/vulkan.radeon.so'
    with (B / name).open('rb') as f:
        r = subprocess.run(A + ['sh', '-c', 'cat > "$1" && chmod 755 "$1"', 'sh', dest], stdin=f, capture_output=True, timeout=60)
    r.check_returncode()
    actual = android('sha256sum', dest).split()[0]
    assert actual == hashlib.sha256((B / name).read_bytes()).hexdigest()

results = []
# Interleave old/new for each architecture and texture, retaining expected failures.
for arch in ['la64', 'arm64']:
    runner = [] if arch == 'la64' else ['/system/bin/berberis_program_runner_arm64']
    for texture in range(8):
        for lod in [0, 1]:
            for tag in ['baseline', 'candidate']:
                prefix = f'{D}/results/{tag}-{arch}-{texture}-{lod}'
                args = A + ['env', 'ORACLE_TEXEL_FETCH=1', 'ORACLE_COPY_CHECK=1', D + '/isolated', D + '/' + tag] + runner + [D + '/render-' + arch, str(texture), '0', str(lod), '2', prefix]
                r = run(args)
                item = dict(driver=tag, arch=arch, texture=texture, lod=lod, rc=r.returncode, stdout=r.stdout, stderr=r.stderr)
                results.append(item)
                with (B / 'matrix.jsonl').open('a') as f:
                    f.write(json.dumps(item) + '\n')
                print(json.dumps(item), flush=True)
(B / 'matrix.json').write_text(json.dumps(results, indent=2))
(B / 'kernel-after.txt').write_text(run(['dmesg']).stdout)
installed_after = android('sha256sum', '/vendor/lib64/hw/vulkan.radeon.so')
assert installed_before == installed_after
(B / 'installed-driver.txt').write_text(installed_after)
print('Installed driver unchanged:', installed_after, flush=True)
