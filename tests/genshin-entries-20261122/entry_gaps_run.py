import glob, os, struct, subprocess, sys
S = "/home/noctis/.local/share/waydroid/data/misc/berberis-aot"
DATA = "/home/noctis/.local/share/waydroid/data"
pid = subprocess.run(["pgrep", "-f", "^com.miHoYo.ys.bilibili$"], capture_output=True, text=True).stdout.split()[0]
lib = None
aots = set()
for line in open("/proc/%s/maps" % pid):
    f = line.split()
    if len(f) >= 6 and f[5].endswith("/libyuanshen.so") and lib is None:
        lib = f[5]
    if len(f) >= 6 and f[5].endswith(".aot"):
        aots.add(f[5])
host_lib = DATA + lib[len("/data"):] if lib.startswith("/data/") else lib
artifact = max(aots, key=lambda p: os.stat(S + "/" + os.path.basename(p)).st_size)
artifact = S + "/" + os.path.basename(artifact)
profiles = sorted(glob.glob(S + "/*.profile"), key=lambda p: struct.unpack_from("<Q", open(p, "rb").read(16), 8)[0])
print("library", lib, os.path.getsize(host_lib))
print("artifact", os.path.basename(artifact)[:16], os.path.getsize(artifact))
print("profile", os.path.basename(profiles[-1])[:16])
sys.stdout.flush()
subprocess.run(["python3", "/root/entry_gaps.py", host_lib, artifact, profiles[-1]])
