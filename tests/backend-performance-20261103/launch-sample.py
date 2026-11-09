from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import run
b=Path(__file__).resolve().parent;tag=sys.argv[1];assert tag.isalnum()
script=r'''from pathlib import Path
import subprocess
b=Path('/home/noctis/backend-performance-20261103');b.mkdir(exist_ok=True)
s=b/'sample.py';s.write_text(CODE)
with (b/(TAG+'.log')).open('w') as f:p=subprocess.Popen(['python3',str(s),TAG],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
print(p.pid)
'''.replace('CODE',repr((b/'sample.py').read_text())).replace('TAG',repr(tag))
run(script,True)
