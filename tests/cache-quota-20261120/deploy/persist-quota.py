#!/usr/bin/env python3
# Remove the per-app JIT disk cache quota (library f2c0aa7c, Berberis
# f52deeb2 with 194ae9cd): change berberis.code_cache_disk_mb from 128 to 0 in
# /var/lib/waydroid/waydroid.cfg [properties] and waydroid_base.prop.
# Older libraries read 0 as unset and keep their 128 MiB default, so a
# library rollback needs no property change. Runs on the device as root.
import configparser, datetime, difflib, hashlib, json, os, re, shutil, subprocess, sys

KEY, OLD, NEW = "berberis.code_cache_disk_mb", "128", "0"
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


def replace_one(text, name):
    pattern = r"^([ \t]*%s[ \t]*=[ \t]*)%s([ \t]*)$" % (re.escape(KEY), OLD)
    found = re.findall(pattern, text, flags=re.M)
    if len(found) != 1:
        sys.exit("ABORT: %s: expected one %s line, found %d" % (name, KEY, len(found)))
    return re.sub(pattern, r"\g<1>%s\g<2>" % NEW, text, count=1, flags=re.M)


cfg_before = open(CFG).read()
base_before = open(BASE).read()
cfg_old, cfg_sections_old = cfg_props(cfg_before)
base_old = base_props(base_before)
if cfg_old.get(KEY) != OLD or base_old.get(KEY) != OLD:
    sys.exit("ABORT: %s is cfg=%r base=%r, expected %s" % (KEY, cfg_old.get(KEY), base_old.get(KEY), OLD))

stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
backup = "%s/deploy-backups/%s-cache-quota-props" % (ROOT, stamp)
os.makedirs(backup)
shutil.copy2(CFG, backup + "/waydroid.cfg.before")
shutil.copy2(BASE, backup + "/waydroid_base.prop.before")
assert sha(backup + "/waydroid.cfg.before") == sha(CFG)
assert sha(backup + "/waydroid_base.prop.before") == sha(BASE)

cfg_after = replace_one(cfg_before, "waydroid.cfg")
base_after = replace_one(base_before, "waydroid_base.prop")
rewrite_in_place(CFG, cfg_after)
rewrite_in_place(BASE, base_after)

# Verify: only this value changed, everything else is unchanged.
cfg_new, cfg_sections_new = cfg_props(open(CFG).read())
base_new = base_props(open(BASE).read())
assert cfg_new == dict(cfg_old, **{KEY: NEW}), "cfg properties mismatch"
assert {s: v for s, v in cfg_sections_new.items() if s != "properties"} == \
       {s: v for s, v in cfg_sections_old.items() if s != "properties"}, "cfg other sections changed"
assert base_new == dict(base_old, **{KEY: NEW}), "base prop mismatch"

live = subprocess.run(LXC + ["/system/bin/getprop", KEY], capture_output=True, text=True).stdout.strip()
result = {
    "time": datetime.datetime.now().astimezone().isoformat(),
    "backup": backup,
    "changed": {KEY: [OLD, NEW]},
    "sha256": {
        "waydroid.cfg.before": sha(backup + "/waydroid.cfg.before"),
        "waydroid.cfg.after": sha(CFG),
        "waydroid_base.prop.before": sha(backup + "/waydroid_base.prop.before"),
        "waydroid_base.prop.after": sha(BASE),
    },
    "stat_after": {p: oct(os.stat(p).st_mode & 0o7777) + " uid=%d gid=%d" % (os.stat(p).st_uid, os.stat(p).st_gid)
                   for p in (CFG, BASE)},
    "live_prop_before_restart": live,
}
json.dump(result, open(backup + "/changes.json", "w"), indent=2)
print(json.dumps(result, indent=2))
for name, old, new in (("waydroid.cfg", cfg_before, open(CFG).read()),
                       ("waydroid_base.prop", base_before, open(BASE).read())):
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True), name + ".before", name))
