from pathlib import Path
import subprocess, json

B = Path('/var/lib/waydroid/deploy-backups/20261026-astc-isolated')
D = '/data/local/tmp/astc-isolated-20261026'
A = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
results = []
for arch in ['la64', 'arm64']:
    runner = [] if arch == 'la64' else ['/system/bin/berberis_program_runner_arm64']
    cases = [('candidate', t, m, False) for t in [0, 5, 6, 7] for m in [1, 2, 3, 4]]
    cases += [(tag, t, 0, True) for tag in ['baseline', 'candidate'] for t in [5, 6, 7]]
    for tag, texture, mode, rebase in cases:
        env = ['env', 'ORACLE_TEXEL_FETCH=1', 'ORACLE_COPY_CHECK=1'] + (['ORACLE_MIP0=1'] if rebase else [])
        prefix = f'{D}/results/extra-{tag}-{arch}-{texture}-{mode}-{rebase}'
        r = subprocess.run(A + env + [D + '/isolated', D + '/' + tag] + runner + [D + '/render-' + arch, str(texture), str(mode), '1', '3', prefix], capture_output=True, text=True, timeout=60)
        item = dict(driver=tag, arch=arch, texture=texture, mode=mode, rebase=rebase, rc=r.returncode, stdout=r.stdout, stderr=r.stderr)
        results.append(item)
        with (B / 'extra.jsonl').open('a') as f:
            f.write(json.dumps(item) + '\n')
        print(tag, arch, texture, mode, rebase, r.returncode, flush=True)
(B / 'extra.json').write_text(json.dumps(results, indent=2))
(B / 'kernel-extra-after.txt').write_text(subprocess.run(['dmesg'], capture_output=True, text=True, check=True).stdout)
assert all(r['rc'] == 0 for r in results), 'Supplemental regression failed'
