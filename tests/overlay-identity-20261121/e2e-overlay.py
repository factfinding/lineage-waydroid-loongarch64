#!/usr/bin/env python3
"""End to end on the device host (root) for berberis.overlay_identity, without
deploying. A guest library under the container's /system lives on an overlay
over the erofs system image: its mapping reports the erofs device, fstat of its
path the overlay's pseudo device.

1. AOT: a second broker in the container, running the candidate library with
   its own store and socket and an inventory of the guest
   /system/lib64/arm64/libc.so only, compiles that library. libc_workout must
   then hit the artifact, and must not with berberis.overlay_identity=0.
2. Persistent JIT cache: two runs of libc_workout (20000 rounds, long enough
   for gear-up, whose regions the cache keeps) with a fresh cache directory.
   With the identity check on, the first run also stores libc's regions and
   the second loads them; with berberis.overlay_identity=0 only the program's
   own regions are stored.

The deployed broker, store and caches are untouched; everything is removed at
the end. usage: e2e-overlay.py CANDIDATE_LIBRARY [--keep]"""
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time

CANDIDATE = sys.argv[1]
D = "/data/local/tmp/aot-overlay-test"
H = "/home/noctis/.local/share/waydroid/data/local/tmp/aot-overlay-test"
SOURCE = "/system/lib64/arm64/libc.so"
PROGRAM = "/data/local/tmp/libc_workout"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]
ENV = ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib"]
failures = []


def check(condition, message):
    print(("PASS " if condition else "FAIL ") + message, flush=True)
    if not condition:
        failures.append(message)


def status():
    r = subprocess.run(LXC + ENV + [f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock",
                                    "/system/bin/berberis_aot", "ctl", "status"],
                       capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout)["aot"]


def run_program(env, rounds="300"):
    """Exit code, output, wall seconds, stderr and pid of one libc_workout run."""
    start = time.time()
    r = subprocess.run(LXC + ["/system/bin/sh", "-c", 'echo pid=$$ >&2; exec "$@"', "sh"] + ENV +
                       env + ["/system/bin/berberis_program_runner_arm64", PROGRAM, rounds],
                       capture_output=True, text=True, timeout=300)
    pid = re.search(r"pid=(\d+)", r.stderr)
    return r.returncode, r.stdout.strip(), time.time() - start, r.stderr, pid and pid.group(1)


def aot_hits(stderr):
    """Hits by the diagnostics lines (every hit up to 20, then every 1000th)."""
    numbers = [int(n) for n in re.findall(r"berberis-aot: hit=(\d+) ", stderr)]
    return max(numbers, default=0)


def cache_records(directory):
    """Records and bytes over the shards of a persistent JIT cache directory."""
    records = size = 0
    for path in glob.glob(directory + "/v3-*.bin"):
        with open(path, "rb") as f:
            header = f.read(16)
        if len(header) == 16:
            records += struct.unpack_from("<Q", header, 8)[0]
        size += os.path.getsize(path)
    return records, size


def cache_hits(pid):
    """The most cache hits a compile-hist line of the run reports (the lines
    are per thread and gear, sampled at powers of two)."""
    r = subprocess.run(LXC + ["/system/bin/logcat", "-d", "--pid", pid],
                       capture_output=True, text=True, timeout=60)
    return max((int(n) for n in re.findall(r"compile-hist tier=\d cache_hits=(\d+)", r.stdout)),
               default=0)


shutil.rmtree(H, ignore_errors=True)
os.makedirs(H + "/lib")
os.makedirs(H + "/store")
shutil.copy(CANDIDATE, H + "/lib/libberberis_arm64.so")
os.chmod(H, 0o755)
os.chmod(H + "/lib", 0o755)
os.chmod(H + "/lib/libberberis_arm64.so", 0o644)
with open(H + "/store/policy", "w") as f:
    f.write("BERBERIS-AOT-POLICY-1\nmode all\n")
with open(H + "/manifest", "w") as f:
    f.write(f"BERBERIS-PACKAGES-1\n0\t{SOURCE}\n")
for path in (H, H + "/store", H + "/store/policy"):  # The broker (system) creates its socket in H.
    os.chown(path, 1000, 1000)
os.chmod(H + "/store", 0o700)
os.chmod(H + "/store/policy", 0o600)

broker = subprocess.Popen(LXC + ENV + ["/system/bin/berberis_aot", "serve-system", D + "/store",
                                       D + "/sock", "/system/bin/berberis_aot_worker"],
                          stdout=open(H + "/../aot-overlay-broker.log", "w"),
                          stderr=subprocess.STDOUT)
try:
    print("== AOT")
    time.sleep(2)
    r = subprocess.run(LXC + ENV + ["/system/bin/berberis_aot", "system-sync", D + "/manifest",
                                    D + "/sock"], capture_output=True, text=True, timeout=120)
    check(r.returncode == 0, f"reconcile with an inventory of {SOURCE} only")
    deadline = time.time() + 600
    while time.time() < deadline:
        aot = status()
        app = next((a for a in aot["apps"] if 0 in a["uids"]), None)
        if app and (app["published"] or app["failed"]) and not aot["running"]:
            break
        time.sleep(5)
    print("store:", app)
    check(app is not None and app["published"] == 1, "the broker compiled and published libc")
    consumer = [f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock", "BERBERIS_CODE_CACHE=0",
                "BERBERIS_AOT_DIAGNOSTICS=1"]
    code, output, seconds, stderr, _ = run_program(consumer + ["BERBERIS_OVERLAY_IDENTITY=0"])
    strict_hits = aot_hits(stderr)
    print(f"overlay_identity=0: exit {code} output {output} hits {strict_hits} {seconds:.2f} s")
    check(code == 0 and strict_hits == 0, "the exact device comparison finds no artifact")
    code, output2, seconds, stderr, _ = run_program(consumer)
    hits = aot_hits(stderr)
    print(f"default: exit {code} output {output2} hits >= {hits} {seconds:.2f} s")
    print("\n".join(l for l in stderr.splitlines() if l.startswith("berberis-aot: hit="))[:400])
    check(code == 0 and output2 == output, "same result")
    check(hits > 0, "the overlay library hits its artifact")

    print("== persistent JIT cache")
    jit = ["BERBERIS_AOT_SYSTEM_SOCKET=/data/local/tmp/aot-overlay-test/none",
           "BERBERIS_CODE_CACHE=1", "BERBERIS_PROFILING=1"]
    results = {}
    for name, extra in (("overlay_identity=0", ["BERBERIS_OVERLAY_IDENTITY=0"]), ("default", [])):
        directory = f"{D}/jit-{len(results)}"
        runs = []
        for attempt in range(2):
            code, output3, seconds, _, pid = run_program(
                jit + extra + [f"BERBERIS_CODE_CACHE_DIR={directory}"], "20000")
            time.sleep(1)
            records, size = cache_records(H + directory[len(D):])
            runs.append((code, output3, seconds, records, size, cache_hits(pid)))
            print(f"{name} run {attempt + 1}: exit {code} output {output3} {seconds:.2f} s, "
                  f"cache records {records} ({size} bytes), cache hits >= {runs[-1][5]}")
        results[name] = runs
    strict, default = results["overlay_identity=0"], results["default"]
    check(all(r[0] == 0 and r[1] == strict[0][1] for r in strict + default),
          "every run: same result")
    check(default[0][3] > 2 * strict[0][3],
          f"the first run stores the overlay library's regions ({strict[0][3]} -> {default[0][3]})")
    check(default[1][5] > strict[1][5],
          f"the second run loads more regions from the cache ({strict[1][5]} -> {default[1][5]})")
    with open(H + "/../aot-overlay-broker.log") as f:
        print("broker log:\n" + f.read()[-1500:])
finally:
    broker.kill()
    subprocess.run(LXC + ["/system/bin/sh", "-c",
                          f"for p in $(pidof berberis_aot berberis_aot_worker); do "
                          f"grep -q {D} /proc/$p/cmdline 2>/dev/null && kill $p; done"], timeout=30)
    time.sleep(1)
    if "--keep" not in sys.argv:
        shutil.rmtree(H, ignore_errors=True)
print("FAILURES:", failures if failures else "none")
sys.exit(1 if failures else 0)
