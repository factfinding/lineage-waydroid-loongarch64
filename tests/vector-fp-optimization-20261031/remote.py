from pathlib import Path
import subprocess, sys

BASE = Path(__file__).resolve().parent
SSH = ['ssh', '-S', '/tmp/codex-astc-check.sock', '-o', 'BatchMode=yes',
       '-o', 'ConnectTimeout=8', 'noctis@192.168.5.22']
ROOT = '/home/noctis/aosp-la64/lineage-waydroid-23.2'
LOG = '/home/noctis/aosp-la64/logs/vector-fp-optimization-20261031'

def run(script, host=False):
    return subprocess.run(SSH + ['ssh la64-root python3 -' if host else 'python3 -'],
                          input=script.encode(), check=True)

if __name__ == '__main__':
    run(Path(sys.argv[2]).read_text(), host=sys.argv[1] == 'host')
