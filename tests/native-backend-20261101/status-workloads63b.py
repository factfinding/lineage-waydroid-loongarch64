from remote import *
run('''from pathlib import Path
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
for name in ['workloads-native63b.exit','workloads-native63b.log']:
 p=b/name;print(name,p.read_text()[-4000:] if p.exists() else 'pending')
''',True)
