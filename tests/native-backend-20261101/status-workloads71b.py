from remote import *
run('''from pathlib import Path
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
for name in ['workloads-native71b.exit','workloads-native71b.log']:
 p=b/name;print(name,p.read_text()[-4000:] if p.exists() else 'pending')
''',True)
