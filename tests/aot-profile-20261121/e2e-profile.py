#!/usr/bin/env python3
"""End-to-end test of profile-selected AOT (berberis.aot_profile_units) without
deploying (root on the device host). Starts a second broker inside the
container from a candidate library, with its own store and socket and an
inventory of one installed source: p13work (gen_p13work.py), an ARM64 program
under /data/app with 300 functions it calls and 100 it never calls. With test
limits (a range above 4 KiB of code is large, 16 offsets compile, batches of
8 offsets) a run reports the functions it executes; the broker must compile
just those, and a second run must hit them. The deployed broker is untouched;
everything is removed at the end."""
import json
import os
import shutil
import struct
import subprocess
import sys
import time

D = "/data/local/tmp/aot-p13-test"
H = "/home/noctis/.local/share/waydroid/data/local/tmp/aot-p13-test"
SOURCE = "/data/app/p13-test/p13work"
SOURCE_HOST = "/home/noctis/.local/share/waydroid/data/app/p13-test/p13work"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]
LIMITS = ["BERBERIS_AOT_FUNCTION_UNITS=1", "BERBERIS_AOT_PROFILE_UNITS=1",
          "BERBERIS_AOT_PROFILE_MIN_BYTES=4096", "BERBERIS_AOT_PROFILE_MIN_OFFSETS=16"]
BROKER_ENV = ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib"] + LIMITS
CONSUMER_ENV = BROKER_ENV + [f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock", "BERBERIS_AOT_PROFILE_BATCH=8",
                             "BERBERIS_CODE_CACHE=0", "BERBERIS_AOT_DIAGNOSTICS=1"]
failures = []


def check(condition, message):
    print(("PASS " if condition else "FAIL ") + message, flush=True)
    if not condition:
        failures.append(message)


def status():
    r = subprocess.run(LXC + BROKER_ENV + [f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock",
                                           "/system/bin/berberis_aot", "ctl", "status"],
                       capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout)["aot"]


def source_entry(aot):
    return next((a for a in aot["apps"] if a["sources"] == 1 and 0 in a["uids"]), None)


def run_program():
    r = subprocess.run(LXC + CONSUMER_ENV + ["/system/bin/berberis_program_runner_arm64", SOURCE, "20"],
                       capture_output=True, text=True, timeout=300)
    hits = [line for line in r.stderr.splitlines() if line.startswith("berberis-aot: hit=")]
    return r.returncode, r.stdout.strip(), hits


def function_symbols(path):
    """name -> (vaddr, size) of the FUNC symbols in .symtab."""
    data = open(path, "rb").read()
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", data, 0x3a)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
    result = {}
    for _, kind, _, _, offset, size, link, _, _, entsize in sections:
        if kind != 2:  # SHT_SYMTAB
            continue
        strtab = sections[link]
        for at in range(offset, offset + size, entsize):
            name, info, _, _, value, length = struct.unpack_from("<IBBHQQ", data, at)
            if info & 0xf == 2:  # STT_FUNC
                start = strtab[4] + name
                result[data[start:data.index(b"\0", start)].decode()] = (value, length)
    return result


def artifact_units():
    """(vaddr, source_size) of each unit of the one artifact, and its magic."""
    names = [n for n in os.listdir(H + "/store") if n.endswith(".aot")]
    if len(names) != 1:
        return None, []
    with open(H + "/store/" + names[0], "rb") as f:
        blob = f.read()
    magic, _, index_offset, units = struct.unpack_from("<4Q", blob)
    result = []
    for i in range(units):
        _, vaddr = struct.unpack_from("<2Q", blob, index_offset + i * 112)
        size, = struct.unpack_from("<I", blob, index_offset + i * 112 + 48)
        result.append((vaddr, size))
    return magic, result


shutil.rmtree(H, ignore_errors=True)
shutil.rmtree(os.path.dirname(SOURCE_HOST), ignore_errors=True)
os.makedirs(os.path.dirname(SOURCE_HOST))
os.chmod(os.path.dirname(SOURCE_HOST), 0o755)
shutil.copy("/root/p13work", SOURCE_HOST)
os.chmod(SOURCE_HOST, 0o755)
os.makedirs(H + "/lib")
os.makedirs(H + "/store")
shutil.copy("/home/noctis/libberberis_arm64-p13.so", H + "/lib/libberberis_arm64.so")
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
symbols = function_symbols(SOURCE_HOST)
called = [symbols[f"f{i}"] for i in range(300)]
unused = [symbols[f"g{i}"] for i in range(100)]

broker = subprocess.Popen(LXC + BROKER_ENV + ["/system/bin/berberis_aot", "serve-system", D + "/store",
                                              D + "/sock", "/system/bin/berberis_aot_worker"],
                          stdout=open(H + "/../aot-p13-broker.log", "w"), stderr=subprocess.STDOUT)
try:
    time.sleep(2)
    r = subprocess.run(LXC + BROKER_ENV + ["/system/bin/berberis_aot", "system-sync", D + "/manifest",
                                           D + "/sock"], capture_output=True, text=True, timeout=120)
    check(r.returncode == 0, "reconcile with an inventory of p13work only")
    aot = status()
    app = source_entry(aot)
    print("before:", app)
    check(app is not None and app["published"] == 0 and app["profile_offsets"] == 0 and
          aot["queue"]["jobs"] + aot["queue"]["priority"] == 0 and not aot["running"],
          "a large range without a profile is not queued")

    code, output, hits = run_program()
    print("first run: exit", code, "output", output, "hits", len(hits))
    check(code == 0 and not hits, "first run: no artifact, no hits")
    time.sleep(2)
    app = source_entry(status())
    print("after the first run:", app)
    check(app["profile_offsets"] >= 16, f"the run reported its translation starts ({app['profile_offsets']})")

    deadline = time.time() + 300
    while time.time() < deadline:
        aot = status()
        app = source_entry(aot)
        if app["published"] >= 1 and not aot["running"]:
            break
        time.sleep(5)
    print("published:", app)
    check(app["published"] == 1 and app["profile_compiled"] == app["profile_offsets"],
          "the profile was compiled and published")
    magic, units = artifact_units()

    def covered(function):
        start = function[0]
        return any(v <= start < v + s for v, s in units)

    covered_called = sum(map(covered, called))
    covered_unused = sum(map(covered, unused))
    print(f"artifact: {len(units)} units; called functions covered {covered_called}/300, "
          f"unused {covered_unused}/100")
    check(magic == 0x32544f413436414c, "a version 2 artifact")
    check(covered_called >= 290, "it covers the executed functions")
    check(covered_unused == 0, "it covers none of the functions never executed")

    code, output2, hits = run_program()
    print("second run: exit", code, "output", output2, "hits", len(hits), hits[:2])
    check(code == 0 and output2 == output, "second run: same result")
    check(len(hits) > 0, "second run: AOT hits")
    time.sleep(2)
    app2 = source_entry(status())
    print("after the second run:", app2)
    check(app2["profile_offsets"] <= app["profile_offsets"] * 1.1 + 8,
          f"the second run adds little to the profile ({app['profile_offsets']} -> {app2['profile_offsets']})")
    with open(H + "/../aot-p13-broker.log") as f:
        print("broker log:\n" + f.read()[-1500:])
finally:
    broker.kill()
    subprocess.run(LXC + ["/system/bin/sh", "-c",
                          f"for p in $(pidof berberis_aot berberis_aot_worker); do "
                          f"grep -q {D} /proc/$p/cmdline 2>/dev/null && kill $p; done"], timeout=30)
    time.sleep(1)
    if "--keep" not in sys.argv:
        shutil.rmtree(H, ignore_errors=True)
        shutil.rmtree(os.path.dirname(SOURCE_HOST), ignore_errors=True)
print("FAILURES:", failures if failures else "none")
sys.exit(1 if failures else 0)
