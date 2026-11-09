from pathlib import Path
import subprocess,json,hashlib
args=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def capture(cmd):return subprocess.check_output(cmd,text=True).strip()
boot=capture(args+['getprop','sys.boot_completed'])
sha=capture(args+['sha256sum','/system/lib64/libberberis_arm64.so']).split()[0]
assert sha=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098',sha
assert boot=='1',boot
out={'boot_completed':boot,'installed_runtime_sha256':sha,'native_candidate_installed':False}
p=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101/installed-state.json');p.write_text(json.dumps(out,indent=2));print(json.dumps(out))
