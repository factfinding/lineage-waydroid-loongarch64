from remote import *
run('''import os,signal
from pathlib import Path
p=Path('/proc/16646/cmdline')
if p.exists() and b'workloads-native62.py' in p.read_bytes():
 os.killpg(16646,signal.SIGTERM)
Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101/workloads-native62.invalid').write_text('Cancelled: overlap with native63 foundation validation on CPU2; exclude performance results. Rerun after latest correctness suite completes.\\n')
''',True)
