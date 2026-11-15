#!/usr/bin/env python3
"""End-to-end test of the AOT control interface without deploying (root on the
device host). Starts a second broker inside the container from a candidate
library, with its own store and socket, feeds it the real package inventory,
and drives it through `berberis_aot ctl`. The deployed broker is untouched;
everything is removed at the end."""
import json
import os
import shutil
import subprocess
import sys
import time

D = "/data/local/tmp/aot-ctl-test"
H = "/home/noctis/.local/share/waydroid/data/local/tmp/aot-ctl-test"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]
ENV = ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib", f"BERBERIS_AOT_SYSTEM_SOCKET={D}/sock"]
failures = []


def check(condition, message):
    print(("PASS " if condition else "FAIL ") + message, flush=True)
    if not condition:
        failures.append(message)


def ctl(*args, expect_ok=True):
    r = subprocess.run(LXC + ENV + ["/system/bin/berberis_aot", "ctl", *args],
                       capture_output=True, text=True, timeout=300)
    try:
        value = json.loads(r.stdout)
    except ValueError:
        print("raw:", r.stdout[:500], r.stderr[:500])
        raise
    if expect_ok and r.returncode != 0:
        print("ctl", args, "->", r.returncode, r.stdout[:400])
    return r.returncode, value


def app_entry(status, package):
    return next((a for a in status["aot"]["apps"] if a["package"] == package), None)


def wait_published(package, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, status = ctl("status")
        app = app_entry(status, package)
        if app and app["published"] + app["failed"] + app["no_entry"] >= app["jobs"] and status["aot"]["active"] is None:
            return status
        time.sleep(3)
    return ctl("status")[1]


shutil.rmtree(H, ignore_errors=True)
os.makedirs(H + "/lib")
os.makedirs(H + "/store")
shutil.copy("/home/noctis/libberberis_arm64-ctl.so", H + "/lib/libberberis_arm64.so")
os.chmod(H, 0o755)
os.chmod(H + "/lib", 0o755)
os.chmod(H + "/lib/libberberis_arm64.so", 0o644)
with open(H + "/store/policy", "w") as f:
    f.write("BERBERIS-AOT-POLICY-1\nmode selected\npaused yes\n")
for path in (H, H + "/store", H + "/store/policy"):  # The broker (system) creates its socket in H.
    os.chown(path, 1000, 1000)
os.chmod(H + "/store", 0o700)
os.chmod(H + "/store/policy", 0o600)

broker = subprocess.Popen(LXC + ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib", "/system/bin/berberis_aot",
                                 "serve-system", D + "/store", D + "/sock", "/system/bin/berberis_aot_worker"],
                          stdout=open(H + "/../aot-ctl-broker.log", "w"), stderr=subprocess.STDOUT)
try:
    time.sleep(2)
    r = subprocess.run(LXC + ["/system/bin/env", f"LD_LIBRARY_PATH={D}/lib", "/system/bin/berberis_aot",
                              "system-sync", "/data/misc/berberis-aot/packages", D + "/sock"],
                       capture_output=True, text=True, timeout=300)
    check(r.returncode == 0, "reconcile with the real inventory")
    code, status = ctl("status")
    aot = status["aot"]
    check(code == 0 and aot["mode"] == "selected" and aot["paused"], "status reports selected + paused")
    check(aot["active"] is None and aot["queue"]["priority"] + aot["queue"]["jobs"] == 0,
          "selected mode with no app on queues nothing")
    named = [a for a in aot["apps"] if not a["package"].startswith("uid:")]
    check(len(named) > 20, f"apps mapped to package names: {len(named)} of {len(aot['apps'])}")
    check(isinstance(status["jit"], dict), f"JIT cache sizes for {len(status['jit'] or {})} apps")
    # A small application: a few jobs, all on stored ELFs or slices.
    candidates = sorted((a for a in named if 1 <= a["jobs"] <= 3 and a["sources"] <= 3),
                        key=lambda a: (a["jobs"], a["package"]))
    target = next((a["package"] for a in candidates if "google" not in a["package"]), candidates[0]["package"])
    print("target:", target, app_entry(status, target))

    code, value = ctl("app", target, "on")
    check(code == 0 and value.get("policy") == "on", "app on")
    _, status = ctl("status")
    check(status["aot"]["active"] is None, "paused: no job starts after app on")
    check(status["aot"]["queue"]["priority"] == app_entry(status, target)["jobs"],
          f"app on queues its jobs first (priority={status['aot']['queue']['priority']})")
    code, value = ctl("resume")
    check(code == 0 and value.get("paused") is False, "resume")
    status = wait_published(target, 900)
    app = app_entry(status, target)
    print("after resume:", app)
    check(app["published"] >= 1 and app["bytes"] > 0 and
          app["published"] + app["failed"] + app["no_entry"] == app["jobs"],
          "app on: every job published or recorded")
    check(status["aot"]["queue"]["jobs"] == 0, "selected mode: other apps stay unqueued")

    code, value = ctl("clear", target, "aot")
    print("clear:", value)
    check(code == 0 and value["aot"]["artifacts"] == app["published"], "clear removes the app's artifacts")
    _, status = ctl("status")
    check(app_entry(status, target)["published"] == 0, "status shows the cleared app empty")

    code, value = ctl("rebuild", target)
    check(code == 0, "rebuild accepted")
    status = wait_published(target, 900)
    app = app_entry(status, target)
    print("after rebuild:", app)
    check(app["published"] >= 1 and app["published"] + app["failed"] + app["no_entry"] == app["jobs"],
          "rebuild compiles every job of the app again (also one cancelled mid-compile)")

    code, value = ctl("app", target, "off")
    _, status = ctl("status")
    check(app_entry(status, target)["policy"] == "off" and not app_entry(status, target)["compile"],
          "app off")
    code, value = ctl("app", target, "default")
    code, value = ctl("mode", "all")
    check(code == 0 and value.get("mode") == "all", "mode all")
    _, status = ctl("status")
    queued = status["aot"]["queue"]["jobs"] + status["aot"]["queue"]["priority"]
    check(queued > 100 or status["aot"]["active"] is not None, f"mode all queues everything ({queued})")
    code, value = ctl("pause")
    time.sleep(2)
    _, status = ctl("status")
    check(status["aot"]["paused"] and status["aot"]["active"] is None, "pause stops the running job")
    code, value = ctl("app", "com.invalid.unknownpkg", "on")
    check(code == 0, "an override for an uninstalled package is kept")
    code, value = ctl("clear", "com.invalid.unknownpkg", "aot", expect_ok=False)
    check(code != 0 and "unknown package" in json.dumps(value), "clear of an unknown package is refused")
    code, value = ctl("mode", "bogus", expect_ok=False)
    check(code != 0, "invalid mode is refused")
    with open(H + "/store/policy") as f:
        print("policy file:\n" + f.read())
finally:
    broker.kill()
    subprocess.run(LXC + ["/system/bin/sh", "-c",
                          f"for p in $(pidof berberis_aot berberis_aot_worker); do "
                          f"grep -q {D} /proc/$p/cmdline 2>/dev/null && kill $p; done"], timeout=30)
    time.sleep(1)
    shutil.rmtree(H, ignore_errors=True)
    if "--keep-lib" not in sys.argv:
        os.remove("/home/noctis/libberberis_arm64-ctl.so")
print("FAILURES:", failures if failures else "none")
sys.exit(1 if failures else 0)
