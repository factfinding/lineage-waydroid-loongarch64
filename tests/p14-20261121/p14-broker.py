#!/usr/bin/env python3
"""Second-tier P1.4 acceptance (root on the device host): test AOT brokers in
the container, one per configuration TAG, each run from the candidate library
in /data/local/tmp/tg-dr with its own store and socket in
/data/local/tmp/p14-aot-TAG and an inventory of the kernel benchmark binaries
staged under /data/app/p14-bench (by run-native-translation-bench.py
--remote-directory). A broker gets the code generation environment of the
benchmark's fa variant (/root/p14-env.txt) plus the TAG's extra settings, so
its keys match those of consumers with the same settings. The deployed broker
is untouched.

usage: p14-broker.py start TAG [NAME=VALUE...]  set up, start, reconcile, wait
       p14-broker.py status TAG                 print the compile state
       p14-broker.py stop                       stop every test broker, remove stores"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

BENCH = "/data/app/p14-bench"
BENCH_HOST = "/home/noctis/.local/share/waydroid/data/app/p14-bench"
TMP_HOST = "/home/noctis/.local/share/waydroid/data/local/tmp"
LIB_HOST = TMP_HOST + "/tg-dr/libberberis_arm64.so"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]


def paths(tag):
    return f"/data/local/tmp/p14-aot-{tag}", f"{TMP_HOST}/p14-aot-{tag}"


def environment(tag, extra=()):
    d, h = paths(tag)
    with open("/root/p14-env.txt") as f:
        env = [line.strip() for line in f if line.strip()]
    if not extra and os.path.exists(h + "/extra-env"):
        with open(h + "/extra-env") as f:
            extra = f.read().split()
    return ["/system/bin/env", f"LD_LIBRARY_PATH={d}/lib"] + env + list(extra)


def status(tag):
    d, _ = paths(tag)
    r = subprocess.run(LXC + environment(tag) + [f"BERBERIS_AOT_SYSTEM_SOCKET={d}/sock",
                                                 "/system/bin/berberis_aot", "ctl", "status"],
                       capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout)["aot"]


def stop():
    subprocess.run(LXC + ["/system/bin/sh", "-c",
                          "for p in $(pidof berberis_aot berberis_aot_worker); do "
                          "grep -q p14-aot /proc/$p/cmdline 2>/dev/null && kill $p; done"],
                   timeout=30)
    time.sleep(1)
    for h in glob.glob(TMP_HOST + "/p14-aot*"):
        shutil.rmtree(h, ignore_errors=True)


def start(tag, extra):
    d, h = paths(tag)
    shutil.rmtree(h, ignore_errors=True)
    sources = sorted(os.path.join(root, name).replace(BENCH_HOST, BENCH, 1)
                     for root, _, names in os.walk(BENCH_HOST) if root.endswith("/aarch64")
                     for name in names)
    if not sources:
        sys.exit("no staged binaries under " + BENCH_HOST)
    os.makedirs(h + "/lib")
    os.makedirs(h + "/store")
    shutil.copy(LIB_HOST, h + "/lib/libberberis_arm64.so")
    with open(h + "/extra-env", "w") as f:
        f.write(" ".join(extra) + "\n")
    for path, mode in ((h, 0o755), (h + "/lib", 0o755), (h + "/lib/libberberis_arm64.so", 0o644),
                       (h + "/extra-env", 0o644)):
        os.chmod(path, mode)
    # The kernels only, as in the rounds before the broker compiled the guest
    # system libraries too (a library without that policy line falls back to
    # the default policy, with one worker).
    with open(h + "/store/policy", "w") as f:
        f.write("BERBERIS-AOT-POLICY-1\nmode all\nworkers 4\nsystem off\n")
    with open(h + "/manifest", "w") as f:
        f.write("BERBERIS-PACKAGES-1\n" + "".join(f"0\t{s}\n" for s in sources))
    for path in (h, h + "/store", h + "/store/policy"):  # The broker (system) owns them.
        os.chown(path, 1000, 1000)
    os.chmod(h + "/store", 0o700)
    os.chmod(h + "/store/policy", 0o600)
    subprocess.Popen(LXC + environment(tag, extra) +
                     ["/system/bin/berberis_aot", "serve-system", d + "/store", d + "/sock",
                      "/system/bin/berberis_aot_worker"],
                     stdout=open(f"{TMP_HOST}/p14-aot-{tag}.log", "w"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    time.sleep(2)
    r = subprocess.run(LXC + environment(tag, extra) + ["/system/bin/berberis_aot", "system-sync",
                                                        d + "/manifest", d + "/sock"],
                       capture_output=True, text=True, timeout=120)
    print(tag, "sync:", r.returncode, r.stderr.strip()[-300:])
    deadline = time.time() + 1800
    while time.time() < deadline:
        aot = status(tag)
        app = next(a for a in aot["apps"] if 0 in a["uids"])
        if not aot["running"] and not aot["queue"]["jobs"] + aot["queue"]["priority"]:
            break
        time.sleep(10)
    print(tag, json.dumps({k: app[k] for k in ("sources", "jobs", "published", "failed",
                                               "no_entry", "bytes", "failures")}))
    # The broker's own inventory count decides; a manifest that differs (it
    # counted 27 of 28 staged files after insnmix joined the vector build) is
    # reported, not hidden.
    if app["sources"] != len(sources):
        print(tag, "manifest", len(sources), "broker sources", app["sources"])
    return app["published"] == app["jobs"] == app["sources"]


if len(sys.argv) >= 3 and sys.argv[1] == "start":
    sys.exit(0 if start(sys.argv[2], sys.argv[3:]) else 1)
elif len(sys.argv) == 3 and sys.argv[1] == "status":
    print(json.dumps(status(sys.argv[2]), indent=1)[:3000])
elif sys.argv[1:] == ["stop"]:
    stop()
else:
    sys.exit(__doc__)
