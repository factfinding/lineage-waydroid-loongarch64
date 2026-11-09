from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import run
run("""from pathlib import Path
b=Path('/home/noctis/backend-optimize-20261103')
for p in sorted(b.glob('*.log')):
 print(p.name,p.read_text(errors='replace')[-2000:])
for p in sorted(b.glob('*.exit')):print(p.name,p.read_text())
""",True)
