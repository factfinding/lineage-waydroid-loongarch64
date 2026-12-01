#!/usr/bin/env python3
"""What the translated host code (AOT artifacts and JIT regions) was doing in
an app-profile capture with ap-capture.py output.

Each sample of generated code is matched to its LoongArch instruction (AOT:
the artifact copy at the sampled file offset; JIT: the dumped region at the
sampled address) and to the two instructions before and after it, then put in
a class: one of the translation overheads recognized from the backend's
sequences, else a plain instruction class.

Usage: translated_mix.py AOT_FUNCTIONS.py OBJDUMP_DIR CAPTURE_DIR TAG LIB_DIR
  CAPTURE_DIR has ap-TAG.script, ap-TAG.jit.{bin,json} and ap-TAG-aot/;
  LIB_DIR has guest libraries, used only to name artifacts by source size."""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile

tool, objdump_dir, cap, tag, libdir = sys.argv[1:6]
exec(open(tool).read().split("\ndef main():")[0])
prefix = "%s/ap-%s" % (cap, tag)

# Artifacts, named after the library of the same size.
sizes = {}
for f in os.listdir(libdir):
    if f.endswith(".so"):
        sizes[os.path.getsize(os.path.join(libdir, f))] = f
arts, art_lib = {}, {}
for f in sorted(os.listdir(prefix + "-aot")):
    p = os.path.join(prefix + "-aot", f)
    with open(p, "rb") as h:
        head = h.read(16)
    # A partial copy (its index is at the end): its samples are left out.
    if len(head) < 16 or struct.unpack_from("<Q", head, 8)[0] != os.path.getsize(p):
        print("跳过不完整的产物", f[:12])
        continue
    a = Artifact(p)
    key = f[:12]
    arts[key] = a
    sb = struct.unpack_from("<Q", a.data, 48)[0]
    art_lib[key] = sizes.get(sb, "aot:" + key)

# JIT regions.
jit = json.load(open(prefix + ".jit.json"))
regions = sorted(jit["regions"], key=lambda r: r["start"])
rstarts = [r["start"] for r in regions]
jit_blob = open(prefix + ".jit.bin", "rb").read()
NAME = re.compile(r"^(.*?)(_lite_la64|_[a-z][a-z0-9_]*?)?_0x([0-9a-f]+)\+(\d+)$")


def region_of(ip):
    i = bisect.bisect_right(rstarts, ip) - 1
    if i >= 0 and ip < regions[i]["start"] + regions[i]["size"]:
        return i
    return None


def jit_label(r):
    m = NAME.match(r["name"])
    if not m:
        return r["name"][:30], "?"
    lib = m.group(1).rsplit("/", 1)[-1]
    return lib, (m.group(2) or "").lstrip("_") or "?"


def group(comm):
    if comm == "UnityMain":
        return "主线程"
    if comm.startswith("Job.Worker"):
        return "Job"
    if comm.startswith(("UnityPreload", "AsyncRead")):
        return "预加载"
    if comm.startswith("UnityGfx"):
        return "渲染"
    return "其他"


# Samples of generated code: (group, kind, source, offset, library, tier).
samples = []
all_samples = collections.Counter()
missing = collections.Counter()  # AOT samples of artifacts not in CAPTURE_DIR.
for line in open(prefix + ".script", errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    g = group(m.group(1).strip())
    all_samples[g] += 1
    all_samples["全部"] += 1
    dso = m.group(6)
    if "memfd:exec" in dso:
        i = region_of(int(m.group(4), 16))
        if i is None:
            continue
        lib, tier = jit_label(regions[i])
        samples.append((g, "JIT", ("j", i), int(m.group(4), 16) - regions[i]["start"], lib, tier))
    elif ".aot" in dso:
        dm = re.match(r"^(.*?)\+0x([0-9a-f]+)$", dso)
        if not dm:
            continue
        key = dm.group(1).rsplit("/", 1)[-1][:12]
        if key in arts:
            samples.append((g, "AOT", ("a", key), int(dm.group(2), 16), art_lib[key], "aot"))
        else:
            missing[key] += 1


def word(src, off):
    if off < 0:
        return b"\0\0\0\0"
    if src[0] == "a":
        return arts[src[1]].data[off:off + 4].ljust(4, b"\0")
    r = regions[src[1]]
    if off + 4 > r["size"]:
        return b"\0\0\0\0"
    return jit_blob[r["offset"] + off:r["offset"] + off + 4]


keys = sorted({(s[2], s[3] + d) for s in samples for d in (-8, -4, 0, 4, 8)})
index = {k: i for i, k in enumerate(keys)}
tmp = tempfile.mkdtemp(prefix="tmix-")
blob = os.path.join(tmp, "w.bin")
with open(blob, "wb") as f:
    for src, off in keys:
        f.write(word(src, off))
subprocess.run([objdump_dir + "/llvm-objcopy", "-I", "binary", "-O", "elf64-loongarch", blob,
                blob + ".o"], check=True)
out = subprocess.run([objdump_dir + "/llvm-objdump", "-D", "-j", ".data", "--no-show-raw-insn",
                      blob + ".o"], capture_output=True, text=True, check=True).stdout
text = [""] * len(keys)
for line in out.splitlines():
    m = re.match(r"^\s*([0-9a-f]+):\s+(.*)$", line)
    if m and int(m.group(1), 16) // 4 < len(text):
        text[int(m.group(1), 16) // 4] = re.sub(r"\s+<.*>$", "", m.group(2).strip())


def split(insn):
    parts = insn.split(None, 1)
    if not parts:
        return "", []
    return parts[0], [x.strip() for x in parts[1].split(",")] if len(parts) > 1 else []


MEM = re.compile(r"^(x?v?f?ld[a-z]*|x?v?f?st[a-z]*|vldrepl|xvldrepl|vstelm|xvstelm)(\.|$)")
BRANCH = {"beq", "bne", "blt", "bge", "bltu", "bgeu", "beqz", "bnez", "bceqz", "bcnez"}


def is_poll_load(i):
    op, a = split(i)
    return op == "ld.bu" and a[:2] == ["$t0", "$s8"]


def is_two(i):
    return i.replace("\t", " ").split() == ["addi.d", "$t1,", "$zero,", "2"]


def classify(w):
    p2, p1, c, n1, n2 = w
    op, a = split(c)
    # Recognized backend sequences first.
    if op == "bstrpick.d" and len(a) == 4 and a[0] == "$t0" and a[2:] == ["55", "0"]:
        return "开销：TBI 地址清理"
    if op == "bnez" and a and a[0] == "$s6":
        return "开销：FPCR 特殊模式守卫"
    if (is_poll_load(c) and is_two(n1)) or (is_two(c) and is_poll_load(p1)) or (
            op == "beq" and a[:2] == ["$t0", "$t1"] and is_two(p1) and is_poll_load(p2)):
        return "开销：信号检查（回边/出口）"
    if (op == "jirl" and a[:2] == ["$zero", "$t0"]) or (
            op == "ld.d" and a == ["$t0", "$t0", "0"] and split(n1)[0] == "jirl"):
        return "开销：分派跳转"
    if op in ("movgr2fcsr", "movfcsr2gr"):
        return "开销：FCSR 读写"
    if op.startswith(("x86", "arm", "setx86", "setarm")) or op in ("movgr2scr", "movscr2gr"):
        return "开销：LBT 标志"
    if MEM.match(op) and len(a) >= 2 and a[1].startswith("$"):
        if a[1] == "$s8":
            return "开销：线程状态访问（$s8）"
        if a[1] == "$sp":
            return "开销：宿主栈（溢出/保存）"
        if a[1] == "$tp":
            return "访存：TLS"
        return "访存：客户机内存"
    if op.startswith(("am", "ll.", "sc.")) or op in ("dbar", "ibar"):
        return "原子/屏障"
    if op in BRANCH:
        return "条件分支"
    if op in ("b", "bl"):
        return "直接跳转"
    if op == "jirl":
        return "间接跳转（返回/调用）"
    if op in ("move", "vori.b") or (op == "vor.v" and len(a) == 3 and a[1] == a[2]):
        return "寄存器搬运"
    if op.startswith(("xv", "v")):
        return "向量运算"
    if op.startswith("f") or op.startswith(("movgr2fr", "movfr2gr", "movfr2cf", "movcf2fr",
                                            "movgr2cf", "movcf2gr")):
        return "FP 标量"
    if op.startswith(("mul", "div", "mod")):
        return "整数乘除"
    if not op:
        return "未识别"
    return "整数运算"


def window(s):
    return [text[index[(s[2], s[3] + d)]] for d in (-8, -4, 0, 4, 8)]


cls = [classify(window(s)) for s in samples]
prev_cls = [classify([""] + window(s)[:4]) for s in samples]

groups = ["全部", "主线程", "Job", "预加载", "渲染", "其他"]
print("采样：全部 %d；生成代码 %d（AOT %d，JIT %d）" % (
    all_samples["全部"], len(samples), sum(1 for s in samples if s[1] == "AOT"),
    sum(1 for s in samples if s[1] == "JIT")))
if missing:
    print("注意：缺产物而未计入的 AOT 采样 %d 个：%s" % (
        sum(missing.values()), ", ".join("%s %d" % kv for kv in missing.most_common(5))))
print("\n== 生成代码占各线程组全部采样的比例")
for kind in ("AOT", "JIT"):
    c = collections.Counter(s[0] for s in samples if s[1] == kind)
    c["全部"] = sum(c.values())
    print("  %-6s" % kind + "".join("  %s %5.1f%%" % (g, 100 * c[g] / all_samples[g]) for g in groups if all_samples[g]))


def table(title, keyfn, sel=lambda s: True, top=None):
    rows = collections.defaultdict(collections.Counter)
    n = collections.Counter()
    for s, c, p in zip(samples, cls, prev_cls):
        if not sel(s):
            continue
        k = keyfn(s, c, p)
        rows[k]["全部"] += 1
        rows[k][s[0]] += 1
        n["全部"] += 1
        n[s[0]] += 1
    print("\n== " + title)
    print("  %-28s" % "" + "".join("%9s" % g for g in groups))
    print("  %-28s" % "样本数" + "".join("%9d" % n[g] for g in groups))
    order = sorted(rows, key=lambda k: -rows[k]["全部"])
    for k in order[:top]:
        print("  %-28s" % k + "".join("%8.1f%%" % (100 * rows[k][g] / n[g] if n[g] else 0) for g in groups))


for kind in ("AOT", "JIT"):
    table("%s 代码：采样落点的宿主指令类别（列内百分比）" % kind, lambda s, c, p: c,
          lambda s, kind=kind: s[1] == kind)
table("全部生成代码：前一条指令的类别（skid 下更接近卡住的指令）", lambda s, c, p: p)


def entry_position(s):
    """Whether the sample is at the first host instructions of a JIT region or
    an AOT entry (where the previous instruction is not in the same code)."""
    if s[1] == "JIT":
        off = s[3]
    else:
        a = arts[s[2][1]]
        i = bisect.bisect_right(a.chunk_starts, (s[3], 1 << 64)) - 1
        start, size, chunk = a.chunk_starts[i]
        lst = a.by_chunk[chunk]
        j = bisect.bisect_right(a.starts[chunk], s[3] - start) - 1
        code_offset, code_size, u = lst[j]
        host = s[3] - start - code_offset
        hosts = [h for h, _ in a.entries.get(u, [(0, 0)])]
        k = bisect.bisect_right(hosts, host) - 1
        off = host - hosts[k] if k >= 0 else host
    return "入口第 1 条" if off == 0 else "入口第 2–4 条" if off < 16 else "其他位置"


table("采样相对于入口的位置（JIT 区域开头 / AOT 单元入口）", lambda s, c, p: entry_position(s))
for kind in ("AOT", "JIT"):
    table("%s：采样相对于入口的位置" % kind, lambda s, c, p: entry_position(s),
          lambda s, kind=kind: s[1] == kind)
table("JIT 代码：档位", lambda s, c, p: s[5], lambda s: s[1] == "JIT")
table("JIT 代码：来源库（前 12）", lambda s, c, p: s[4], lambda s: s[1] == "JIT", 12)
table("AOT 代码：来源库（前 12）", lambda s, c, p: s[4], lambda s: s[1] == "AOT", 12)

over = collections.Counter()
tot = collections.Counter()
for s, c in zip(samples, cls):
    tot[(s[0], s[1])] += 1
    tot[("全部", s[1])] += 1
    if c.startswith("开销"):
        over[(s[0], s[1])] += 1
        over[("全部", s[1])] += 1
print("\n== 落在已识别翻译开销序列上的采样比例（下限：只算识别出的序列）")
for kind in ("AOT", "JIT"):
    print("  %-6s" % kind + "".join("  %s %5.1f%%" % (g, 100 * over[(g, kind)] / tot[(g, kind)])
                                    for g in groups if tot[(g, kind)]))
mn = collections.Counter(split(text[index[(s[2], s[3])]])[0] for s in samples)
print("\n== 最常见的助记符：" + ", ".join("%s %.1f%%" % (k, 100 * v / len(samples)) for k, v in mn.most_common(25)))


def partition(s, c, p):
    pos = entry_position(s)
    if pos == "入口第 1 条":
        return "进入代码（入口第 1 条）"
    if c.startswith("开销"):
        return c
    if c.startswith("访存：客户机"):
        return "工作：客户机内存访问"
    if c in ("整数运算", "整数乘除", "FP 标量", "向量运算", "原子/屏障"):
        return "工作：运算"
    if c in ("条件分支", "直接跳转", "间接跳转（返回/调用）"):
        return "控制流"
    return c


table("不重叠的划分：先算入口第 1 条，再按类别", partition)
for kind in ("AOT", "JIT"):
    table("%s：不重叠的划分" % kind, partition, lambda s, kind=kind: s[1] == kind)
ent = collections.Counter()
for s in samples:
    if s[0] == "主线程" and entry_position(s) == "入口第 1 条":
        ent[(s[1], split(text[index[(s[2], s[3])]])[0])] += 1
print("\n== 主线程：入口第 1 条指令的助记符：" + ", ".join(
    "%s %s %d" % (k[0], k[1], v) for k, v in ent.most_common(10)))
