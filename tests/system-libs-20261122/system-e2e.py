#!/usr/bin/env python3
"""Guest system libraries in the system AOT store (root on the device host).

start ENVFILE: a test broker from the candidate library in
  /data/local/tmp/tg-dr, with its own store and socket in
  /data/local/tmp/sys-aot, an empty package inventory and mode selected, so
  it compiles only the guest system libraries (/system/lib64/arm64 and the
  guest linker). Waits until they are compiled and prints the "system"
  status. ENVFILE holds the consumers' code generation settings, one
  NAME=VALUE per line (the broker compiles with the same).
run ENVFILE UID BINARY [ARGS...]: runs an ARM64 program as UID (0 or an app
  UID) against that broker and against none, with AOT diagnostics and the
  Berberis perf map, and prints for each the AOT artifacts it mapped (all
  are system libraries, since the inventory is empty), the AOT hits and the
  JIT translations.
stop: stops the test broker and removes its directory.

The deployed broker and store are untouched."""
import json
import os
import shutil
import subprocess
import sys
import time

TMP_HOST = "/home/noctis/.local/share/waydroid/data/local/tmp"
D, H = "/data/local/tmp/sys-aot", TMP_HOST + "/sys-aot"
LIB_HOST = TMP_HOST + "/tg-dr/libberberis_arm64.so"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]


def settings(envfile):
    with open(envfile) as f:
        return [line.strip() for line in f
                if line.strip() and not line.startswith(("LD_LIBRARY_PATH=",
                                                          "BERBERIS_AOT_SYSTEM_SOCKET="))]


def environment(envfile):
    return ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib"] + settings(envfile)


def status(envfile):
    r = subprocess.run(LXC + environment(envfile) + [f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock",
                                                     "/system/bin/berberis_aot", "ctl", "status"],
                       capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout)["aot"]


def stop():
    subprocess.run(LXC + ["/system/bin/sh", "-c",
                          "for p in $(pidof berberis_aot berberis_aot_worker); do "
                          "grep -q sys-aot /proc/$p/cmdline 2>/dev/null && kill $p; done"],
                   timeout=30)
    time.sleep(1)
    shutil.rmtree(H, ignore_errors=True)


def start(envfile):
    stop()
    os.makedirs(H + "/lib")
    os.makedirs(H + "/store")
    shutil.copy(LIB_HOST, H + "/lib/libberberis_arm64.so")
    for path, mode in ((H, 0o755), (H + "/lib", 0o755), (H + "/lib/libberberis_arm64.so", 0o644)):
        os.chmod(path, mode)
    with open(H + "/store/policy", "w") as f:
        f.write("BERBERIS-AOT-POLICY-1\nmode selected\nworkers 4\n")
    with open(H + "/manifest", "w") as f:
        f.write("BERBERIS-PACKAGES-1\n")
    for path in (H, H + "/store", H + "/store/policy"):  # The broker (system) owns them.
        os.chown(path, 1000, 1000)
    os.chmod(H + "/store", 0o700)
    os.chmod(H + "/store/policy", 0o600)
    subprocess.Popen(LXC + environment(envfile) +
                     ["/system/bin/berberis_aot", "serve-system", D + "/store", D + "/sock",
                      "/system/bin/berberis_aot_worker"],
                     stdout=open(TMP_HOST + "/sys-aot.log", "w"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    time.sleep(2)
    started = time.time()
    r = subprocess.run(LXC + environment(envfile) + ["/system/bin/berberis_aot", "system-sync",
                                                     D + "/manifest", D + "/sock"],
                       capture_output=True, text=True, timeout=120)
    print("sync:", r.returncode, r.stderr.strip()[-300:])
    deadline = time.time() + 1800
    while time.time() < deadline:
        aot = status(envfile)
        if not aot["running"] and not aot["queue"]["jobs"] + aot["queue"]["priority"]:
            break
        time.sleep(5)
    system = aot.get("system")
    print("compiled in %.0f s:" % (time.time() - started), json.dumps(system))
    return bool(system) and system["published"] == system["jobs"] > 0


def run(envfile, uid, binary, args):
    base = settings(envfile) + ["BERBERIS_AOT_DIAGNOSTICS=1", "BERBERIS_PROFILING=1"]
    results = {}
    for label, socket in (("system-aot", D + "/sock"), ("none", D + "/none")):
        env = [f"LD_LIBRARY_PATH={D}/lib", f"BERBERIS_AOT_SYSTEM_SOCKET={socket}"] + base
        user = [] if uid == "0" else ["-u", uid, "-g", uid]
        command = (["lxc-attach", *user, "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--",
                    "/system/bin/env"] + env + ["/system/bin/berberis_program_runner_arm64", binary] +
                   args)
        proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        pid, nspid, maps = None, None, ""
        while proc.poll() is None:
            if pid is None:
                for entry in os.listdir("/proc"):
                    try:
                        cmd = open(f"/proc/{entry}/cmdline", "rb").read().split(b"\0")
                    except OSError:
                        continue
                    if cmd and cmd[0].endswith(b"berberis_program_runner_arm64") and \
                            binary.encode() in cmd:
                        pid = int(entry)
            if pid is not None:
                try:
                    maps = open(f"/proc/{pid}/maps").read() or maps
                    if nspid is None:
                        nspid = [l.split()[-1] for l in open(f"/proc/{pid}/status")
                                 if l.startswith("NSpid")][0]
                except (OSError, IndexError):
                    pass
            time.sleep(0.02)
        stderr = proc.stderr.read()
        artifacts = sorted({line.split()[5].rsplit("/", 1)[1] for line in maps.splitlines()
                            if len(line.split()) >= 6 and line.split()[5].endswith(".aot")})
        hits = [line for line in stderr.splitlines() if "berberis-aot: hit=" in line]
        last = int(hits[-1].split("hit=")[1].split()[0]) if hits else 0
        # The Berberis perf map lists every JIT translation (lite and hot); an
        # app UID cannot write it into /data/local/tmp.
        jit = None
        perf_map = os.path.join(TMP_HOST, f"perf-{nspid}.map")
        if nspid and os.path.exists(perf_map):
            jit = sum(1 for _ in open(perf_map))
            os.unlink(perf_map)
        results[label] = {"exit": proc.returncode, "artifacts": len(artifacts), "hits": last,
                          "jit_translations": jit}
        print(label, json.dumps(results[label]))
    return results["system-aot"]["artifacts"] > 0 and results["system-aot"]["hits"] > 0


if len(sys.argv) == 3 and sys.argv[1] == "start":
    sys.exit(0 if start(sys.argv[2]) else 1)
elif len(sys.argv) >= 5 and sys.argv[1] == "run":
    sys.exit(0 if run(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]) else 1)
elif sys.argv[1:] == ["stop"]:
    stop()
else:
    sys.exit(__doc__)
