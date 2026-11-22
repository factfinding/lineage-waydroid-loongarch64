import sys, subprocess, re, io, contextlib
pid = subprocess.run(["pgrep", "-f", "^com.miHoYo.ys.bilibili$"], capture_output=True, text=True).stdout.split()[0]
g = {}
sys.argv = ["live_misses.py", pid]
src = open("/root/live_misses.py").read().split("# Where JIT regions continue")[0]
with contextlib.redirect_stdout(io.StringIO()):
    exec(src, g)
now_entry = {off for off in g["lite"] if off in g["entry_set"]}
now_all = set(g["lite"])
# The previous session: its first-gear starts as file offsets.
maps = []
for line in open("/root/yuanshen-maps-28076.txt"):
    f = line.split()
    lo, hi = (int(x, 16) for x in f[0].split("-"))
    maps.append((lo, hi, int(f[2], 16)))
LINE = re.compile(r"^\S+ \S+ .*libyuanshen\.so_lite_la64(?:_prefix)?_0x([0-9a-f]+)\+\d+$")
old = set()
for line in open("/root/genshin-perf-28076-final.map", errors="replace"):
    m = LINE.match(line.rstrip())
    if m:
        a = int(m.group(1), 16)
        for lo, hi, off in maps:
            if lo <= a < hi:
                old.add(a - lo + off)
print("first-gear starts: previous session %d, now %d, in both %d" % (len(old), len(now_all), len(old & now_all)))
print("at-entry misses now %d; also a first-gear start in the previous session: %d (%.0f%%)" % (
    len(now_entry), len(now_entry & old), 100.0 * len(now_entry & old) / max(len(now_entry), 1)))
print("genshin /proc/PID/maps lines: %d; vm.max_map_count %s" % (
    sum(1 for _ in open("/proc/%s/maps" % pid)), open("/proc/sys/vm/max_map_count").read().strip()))
