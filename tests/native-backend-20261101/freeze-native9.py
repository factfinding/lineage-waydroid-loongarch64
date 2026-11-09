from remote import *
run('''from pathlib import Path
import shutil,hashlib,json,tarfile
root=Path(ROOT);b=Path(LOG);tag='native9';out=root/'out/target/product/waydroid_loongarch64'
assert (b/'build-native9.exit').read_text().strip()=='0'
files={'tests':'data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests','libberberis_arm64.so':'system/lib64/libberberis_arm64.so','runner':'system/bin/berberis_program_runner_arm64','berberis_aot':'system/bin/berberis_aot','berberis_aot_worker':'system/bin/berberis_aot_worker'}
p=b/tag;p.mkdir(exist_ok=True)
for n,f in files.items():shutil.copy2(out/f,p/n)
hashes={n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in files}
(b/(tag+'-hashes.json')).write_text(json.dumps(hashes,indent=2))
with tarfile.open(b/(tag+'.tar.gz'),'w:gz') as t:
 for n in files:t.add(p/n,arcname=n)
print(hashes)
'''.replace('ROOT',repr(ROOT)).replace('LOG',repr(LOG)))
