#!/usr/bin/env python3
# Persist the four conversion switches (user-approved 2026-11-19)
# in /var/lib/waydroid/waydroid.cfg [properties] and waydroid_base.prop, the
# same way berberis.unified_native is persisted. Runs on the device as root.
import configparser, datetime, difflib, hashlib, json, os, shutil, subprocess, sys

NEW = [("berberis.native_fp_round", "1"), ("berberis.native_fp_fixed", "1"), ("berberis.native_ucvtf64", "1"), ("berberis.native_fp_vconvert", "1")]
ROOT = "/var/lib/waydroid"
CFG = ROOT + "/waydroid.cfg"
BASE = ROOT + "/waydroid_base.prop"
LXC = ["lxc-attach", "-P", ROOT + "/lxc", "-n", "waydroid", "--"]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def cfg_props(text):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read_string(text)
    return dict(parser["properties"]), {s: dict(parser[s]) for s in parser.sections()}


def base_props(text):
    rows = {}
    for line in text.splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            rows[key.strip()] = value.strip()
    return rows


def rewrite_in_place(path, text):
    # Keep inode, owner and mode: truncate and write the same file.
    with open(path, "r+") as handle:
        handle.seek(0)
        handle.write(text)
        handle.truncate()
        handle.flush()
        os.fsync(handle.fileno())


cfg_before = open(CFG).read()
base_before = open(BASE).read()
cfg_old, cfg_sections_old = cfg_props(cfg_before)
base_old = base_props(base_before)

present = [k for k, _ in NEW if k in cfg_old or k in base_old]
if present:
    sys.exit("ABORT: already present, refusing to duplicate: %s" % present)

stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
backup = "%s/deploy-backups/%s-conversion-switches" % (ROOT, stamp)
os.makedirs(backup)
shutil.copy2(CFG, backup + "/waydroid.cfg.before")
shutil.copy2(BASE, backup + "/waydroid_base.prop.before")
assert sha(backup + "/waydroid.cfg.before") == sha(CFG)
assert sha(backup + "/waydroid_base.prop.before") == sha(BASE)

# waydroid.cfg: insert after the last non-empty line of [properties].
lines = cfg_before.splitlines(keepends=True)
start = next(i for i, l in enumerate(lines) if l.strip() == "[properties]")
end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
last = max(i for i in range(start, end) if lines[i].strip())
if not lines[last].endswith("\n"):
    lines[last] += "\n"
lines[last + 1:last + 1] = ["%s = %s\n" % kv for kv in NEW]
cfg_after = "".join(lines)

base_after = base_before if base_before.endswith("\n") else base_before + "\n"
base_after += "".join("%s=%s\n" % kv for kv in NEW)

rewrite_in_place(CFG, cfg_after)
rewrite_in_place(BASE, base_after)

# Verify: exactly the new key were added, everything else is unchanged.
cfg_new, cfg_sections_new = cfg_props(open(CFG).read())
base_new = base_props(open(BASE).read())
expected_cfg = dict(cfg_old, **dict(NEW))
expected_base = dict(base_old, **dict(NEW))
assert cfg_new == expected_cfg, "cfg properties mismatch"
assert {s: v for s, v in cfg_sections_new.items() if s != "properties"} == \
       {s: v for s, v in cfg_sections_old.items() if s != "properties"}, "cfg other sections changed"
assert base_new == expected_base, "base prop mismatch"

live = {}
for key, _ in NEW + [("berberis.unified_native", "1")]:
    live[key] = subprocess.run(LXC + ["/system/bin/getprop", key], capture_output=True, text=True).stdout.strip()

result = {
    "time": datetime.datetime.now().astimezone().isoformat(),
    "backup": backup,
    "added": dict(NEW),
    "sha256": {
        "waydroid.cfg.before": sha(backup + "/waydroid.cfg.before"),
        "waydroid.cfg.after": sha(CFG),
        "waydroid_base.prop.before": sha(backup + "/waydroid_base.prop.before"),
        "waydroid_base.prop.after": sha(BASE),
    },
    "stat_after": {p: oct(os.stat(p).st_mode & 0o7777) + " uid=%d gid=%d" % (os.stat(p).st_uid, os.stat(p).st_gid) for p in (CFG, BASE)},
    "live_props": live,
}
json.dump(result, open(backup + "/changes.json", "w"), indent=2)
print(json.dumps(result, indent=2))
for name, old, new in (("waydroid.cfg", cfg_before, open(CFG).read()), ("waydroid_base.prop", base_before, open(BASE).read())):
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), name + ".before", name))
