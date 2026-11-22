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
order ENVFILE: one worker, the guest system libraries and the staged kernel
  benchmark binaries (/data/app/p14-bench) as the sources of an installed
  application set on, so both are priority work; checks that no application
  source is published before every system library is done.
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


def setup(envfile, policy, manifest):
    stop()
    os.makedirs(H + "/lib")
    os.makedirs(H + "/store")
    shutil.copy(LIB_HOST, H + "/lib/libberberis_arm64.so")
    for path, mode in ((H, 0o755), (H + "/lib", 0o755), (H + "/lib/libberberis_arm64.so", 0o644)):
        os.chmod(path, mode)
    with open(H + "/store/policy", "w") as f:
        f.write(policy)
    with open(H + "/manifest", "w") as f:
        f.write(manifest)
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
    return started


def start(envfile):
    started = setup(envfile, "BERBERIS-AOT-POLICY-1\nmode selected\nworkers 4\n",
                    "BERBERIS-PACKAGES-1\n")
    deadline = time.time() + 1800
    while time.time() < deadline:
        aot = status(envfile)
        if not aot["running"] and not aot["queue"]["jobs"] + aot["queue"]["priority"]:
            break
        time.sleep(5)
    system = aot.get("system")
    print("compiled in %.0f s:" % (time.time() - started), json.dumps(system))
    return bool(system) and system["jobs"] > 0 and \
        system["published"] + system["no_entry"] == system["jobs"]


def order(envfile):
    # An installed application with an app UID: its policy "on" makes the
    # staged benchmark binaries, listed under its UID, priority work.
    package = uid = None
    for line in open(os.path.dirname(TMP_HOST) + "/../system/packages.list"):
        fields = line.split()
        if len(fields) >= 2 and fields[1].isdigit() and 10000 <= int(fields[1]) < 20000:
            package, uid = fields[0], int(fields[1])
            break
    bench_host = os.path.dirname(os.path.dirname(TMP_HOST)) + "/app/p14-bench"
    sources = sorted(os.path.join(root, name).replace(bench_host, "/data/app/p14-bench", 1)
                     for root, _, names in os.walk(bench_host) if root.endswith("/aarch64")
                     for name in names)
    if not package or not sources:
        sys.exit("no application UID or no staged binaries")
    started = setup(envfile, f"BERBERIS-AOT-POLICY-1\nmode selected\nworkers 1\napp {package} on\n",
                    "BERBERIS-PACKAGES-1\n" + "".join(f"{uid}\t{s}\n" for s in sources))
    first_app, system_done, ok = None, None, True
    deadline = time.time() + 3600
    while time.time() < deadline:
        aot = status(envfile)
        system = aot["system"]
        app = next((a for a in aot["apps"] if a["package"] == package), {"published": 0})
        now = time.time() - started
        done = system["published"] + system["no_entry"] + system["failed"] == system["jobs"]
        if done and system_done is None:
            system_done = now
        if app["published"] and first_app is None:
            first_app = now
            if not done:
                ok = False
                print("application source published at %.0f s with system %d/%d" %
                      (now, system["published"], system["jobs"]))
        if not aot["running"] and not aot["queue"]["jobs"] + aot["queue"]["priority"]:
            break
        time.sleep(1)
    print(json.dumps({"package": package, "sources": len(sources), "system_done_s": system_done,
                      "first_application_s": first_app, "system": system,
                      "application_published": app["published"]}))
    return ok and system_done is not None and first_app is not None and first_app >= system_done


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
elif len(sys.argv) == 3 and sys.argv[1] == "order":
    ok = order(sys.argv[2])
    print("order", "ok" if ok else "FAILED")
    sys.exit(0 if ok else 1)
elif len(sys.argv) >= 5 and sys.argv[1] == "run":
    sys.exit(0 if run(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]) else 1)
elif sys.argv[1:] == ["stop"]:
    stop()
else:
    sys.exit(__doc__)
