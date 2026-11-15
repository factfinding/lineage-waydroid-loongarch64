#!/usr/bin/env python3
"""Re-run the system AOT worker by hand on the sources that failed with exit 1,
with the same arguments the broker uses, so its stderr (normally discarded by
init) shows the error. Runs as root on the device host; the worker runs inside
the container as nobody (it refuses any other UID). Outputs go to a scratch
directory that is removed at the end."""
import os
import struct
import subprocess
import sys
import time
import zipfile

FLAGS = "432345163721867135"  # the system profile, from the broker's worker argv
HWCAP = "122879"
BUDGET = "3600"
D = "/data/local/tmp/aot-diag"
H = "/home/noctis/.local/share/waydroid/data/local/tmp/aot-diag"
pid = subprocess.run(["lxc-info", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "-pH"],
                     capture_output=True, text=True).stdout.strip()
ROOT = f"/proc/{pid}/root"


def resolve(pattern_dir, package, rel):
    base = ROOT + "/data/app"
    for top in os.listdir(base):
        for d in os.listdir(os.path.join(base, top)):
            if d.startswith(package + "-"):
                return f"/data/app/{top}/{d}/{rel}"
    sys.exit(f"{package} not found")


def arm64(head):
    return (len(head) >= 20 and head[:4] == b"\x7fELF" and head[4] == 2 and head[5] == 1
            and struct.unpack_from("<H", head, 18)[0] == 183)


def slices(path):
    """Same rule as aot::SourceRanges for an APK."""
    out = []
    with open(ROOT + path, "rb") as f:
        z = zipfile.ZipFile(f)
        for info in z.infolist():
            n = info.filename
            if not (n.startswith("lib/arm64-v8a/") and n.endswith(".so")):
                continue
            if info.compress_type != 0 or info.file_size != info.compress_size:
                continue
            f.seek(info.header_offset)
            nlen, xlen = struct.unpack_from("<HH", f.read(30), 26)
            off = info.header_offset + 30 + nlen + xlen
            f.seek(off)
            if off % 4096 == 0 and arm64(f.read(64)):
                out.append((off, info.file_size, n))
    return out


os.makedirs(H, exist_ok=True)
os.chmod(H, 0o777)
clash = resolve(None, "com.supercell.clashroyale", "lib/arm64/libapp.so")
youtube = resolve(None, "com.google.android.youtube", "split_config.arm64_v8a.apk")
jobs = [(clash, 0, 0, "libapp.so")]
jobs += [(youtube, off, size, name) for off, size, name in slices(youtube)]
for i, (src, off, size, name) in enumerate(jobs):
    print(f"== {src.split('/')[-3] if off == 0 else src.split('/')[-2]} {name} "
          f"offset={off} size={size or os.path.getsize(ROOT + src)}", flush=True)
    cmd = (f"cd {D} && /system/bin/berberis_aot_worker worker 3 4 {FLAGS} {HWCAP} {off} {size} 0 "
           f"{BUDGET} 3<'{src}' 4<>'{D}/out-{i}'; echo exit=$?")
    start = time.time()
    r = subprocess.run(["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid",
                        "-u", "65534", "-g", "65534", "--", "/system/bin/sh", "-c", cmd],
                       capture_output=True, text=True, timeout=4000)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(f"   {time.time() - start:.1f} s wall, output {os.path.getsize(f'{H}/out-{i}') if os.path.exists(f'{H}/out-{i}') else 0} bytes")
    for line in out[-8:]:
        print("   " + line[:300])
subprocess.run(["rm", "-rf", H])
