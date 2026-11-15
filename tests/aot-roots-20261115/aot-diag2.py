#!/usr/bin/env python3
"""Run the system AOT worker from a candidate library (LD_LIBRARY_PATH) on the
three sources that had no entry points, plus one normal library, as the broker
would (nobody, system profile, entry 0). Prints exit status, unit output size
and the worker's logcat line. Runs as root on the device host; staged files are
removed at the end."""
import os
import shutil
import struct
import subprocess
import time
import zipfile

FLAGS, HWCAP, BUDGET = "432345163721867135", "122879", "3600"
D = "/data/local/tmp/aot-roots"
H = "/home/noctis/.local/share/waydroid/data/local/tmp/aot-roots"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid"]
pid = subprocess.run(["lxc-info", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "-pH"],
                     capture_output=True, text=True).stdout.strip()
ROOT = f"/proc/{pid}/root"


def find(package, rel):
    base = ROOT + "/data/app"
    for top in os.listdir(base):
        for d in os.listdir(os.path.join(base, top)):
            if d.startswith(package + "-"):
                return f"/data/app/{top}/{d}/{rel}"


def member(apk, name):
    with open(ROOT + apk, "rb") as f:
        z = zipfile.ZipFile(f)
        info = z.getinfo(name)
        f.seek(info.header_offset)
        nlen, xlen = struct.unpack_from("<HH", f.read(30), 26)
        return info.header_offset + 30 + nlen + xlen, info.file_size


os.makedirs(H, exist_ok=True)
os.chmod(H, 0o755)
shutil.copy("/home/noctis/libberberis_arm64-roots.so", H + "/libberberis_arm64.so")
os.chmod(H + "/libberberis_arm64.so", 0o644)
yt = find("com.google.android.youtube", "split_config.arm64_v8a.apk")
jobs = [(find("com.supercell.clashroyale", "lib/arm64/libapp.so"), 0, 0, "clashroyale libapp.so")]
for name in ["librenderer_gl_android.so", "librenderer_gl_android_v1.so", "librive-android.so"]:
    off, size = member(yt, "lib/arm64-v8a/" + name)
    jobs.append((yt, off, size, "youtube " + name))
out_dir = H + "/out"
os.makedirs(out_dir, exist_ok=True)
os.chmod(out_dir, 0o777)
since = subprocess.run(LXC + ["--", "/system/bin/date", "+%m-%d %H:%M:%S.000"],
                       capture_output=True, text=True).stdout.strip()
for i, (src, off, size, label) in enumerate(jobs):
    cmd = (f"LD_LIBRARY_PATH={D} /system/bin/berberis_aot_worker worker 3 4 {FLAGS} {HWCAP} "
           f"{off} {size} 0 {BUDGET} 3<'{src}' 4<>'{D}/out/{i}'; echo exit=$?")
    start = time.time()
    r = subprocess.run(LXC + ["-u", "65534", "-g", "65534", "--", "/system/bin/sh", "-c", cmd],
                       capture_output=True, text=True, timeout=4000)
    status = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("exit=", "berberis-aot-worker"))]
    print(f"== {label}: {time.time() - start:.1f} s, output {os.path.getsize(f'{out_dir}/{i}')} bytes, {' | '.join(status)}")
time.sleep(1)
log = subprocess.run(LXC + ["--", "/system/bin/logcat", "-d", "-T", since],
                     capture_output=True, text=True).stdout
for line in log.splitlines():
    if "berberis-aot: worker failed" in line:
        print("logcat: " + line[:260])
shutil.rmtree(H)
os.remove("/home/noctis/libberberis_arm64-roots.so")
