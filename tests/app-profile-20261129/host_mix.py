#!/usr/bin/env python3
"""What the translated host code was doing when sampled: each AOT sample's
LoongArch instruction (read from the artifact at the sampled file offset and
disassembled) is put in a class, per thread group.

Usage: host_mix.py AOT_FUNCTIONS.py OBJDUMP_DIR SCRIPT KEY=ARTIFACT.aot [...]
  OBJDUMP_DIR has llvm-objcopy and llvm-objdump with LoongArch support.
  ARTIFACT.aot is the whole artifact the samples ran (same file as on the device).

Skid: a sample usually names the instruction after the one that held the
pipeline, so the class of the previous instruction is reported as well."""
import collections
import os
import re
import subprocess
import sys
import tempfile

tool, objdump_dir, script = sys.argv[1:4]
exec(open(tool).read().split("\ndef main():")[0])
arts = {}
for a in sys.argv[4:]:
    k, p = a.split("=", 1)
    arts[k] = Artifact(p)
    assert arts[k].complete, "%s is not a whole artifact" % p


def group(comm):
    if comm == "UnityMain":
        return "主线程"
    if comm.startswith("Job.Worker"):
        return "Job 线程"
    if comm.startswith("UnityPreload") or comm.startswith("AsyncRead"):
        return "预加载"
    if comm.startswith("UnityGfx"):
        return "渲染"
    return "其他"


samples = []  # (group, key, offset)
total = collections.Counter()
for line in open(script, errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    g = group(m.group(1).strip())
    total[g] += 1
    dm = re.match(r"^(.*?)(?:\+0x([0-9a-f]+))?$", m.group(6))
    path, off = dm.group(1), dm.group(2)
    if not path.endswith(".aot") or off is None:
        continue
    key = path.rsplit("/", 1)[-1][:12]
    if key in arts:
        samples.append((g, key, int(off, 16)))

# Disassemble every sampled word and the word before it, in one object.
words = sorted({(k, o - d) for _, k, o in samples for d in (0, 4)})
index = {w: i for i, w in enumerate(words)}
tmp = tempfile.mkdtemp(prefix="host-mix-")
blob = os.path.join(tmp, "w.bin")
with open(blob, "wb") as f:
    for k, o in words:
        f.write(arts[k].data[o:o + 4])
subprocess.run([objdump_dir + "/llvm-objcopy", "-I", "binary", "-O", "elf64-loongarch", blob,
                blob + ".o"], check=True)
out = subprocess.run([objdump_dir + "/llvm-objdump", "-D", "-j", ".data", "--no-show-raw-insn", blob + ".o"],
                     capture_output=True, text=True, check=True).stdout
text = [None] * len(words)
for line in out.splitlines():
    m = re.match(r"^\s*([0-9a-f]+):\s+(.*)$", line)
    if m:
        i = int(m.group(1), 16) // 4
        if i < len(text):
            text[i] = m.group(2).strip()

MEM = re.compile(r"^(x?v?f?ld[a-z]*|x?v?f?st[a-z]*|preld[x]?|vldrepl|xvldrepl|vstelm|xvstelm)\b")
BRANCH = {"beq", "bne", "blt", "bge", "bltu", "bgeu", "beqz", "bnez", "bceqz", "bcnez"}


def classify(insn):
    if not insn:
        return "未识别"
    parts = insn.split(None, 1)
    op = parts[0]
    ops = [x.strip() for x in parts[1].split(",")] if len(parts) > 1 else []
    if op.startswith(("am", "ll.", "sc.")) or op in ("dbar", "ibar"):
        return "原子/屏障"
    if MEM.match(op) and len(ops) >= 2 and ops[1].startswith("$"):
        base = ops[1]
        if op.startswith("preld"):
            return "访存：预取"
        if base == "$s8":
            return "访存：线程状态（$s8）"
        if base == "$sp":
            return "访存：宿主栈（溢出/保存）"
        if base == "$tp":
            return "访存：TLS"
        return "访存：客户机内存"
    if op in BRANCH:
        return "条件分支"
    if op in ("b", "bl"):
        return "直接跳转/调用"
    if op == "jirl":
        if ops[:3] == ["$zero", "$ra", "0"]:
            return "间接跳转：返回"
        if ops and ops[0] == "$ra":
            return "间接跳转：调用"
        return "间接跳转"
    if op in ("movgr2fcsr", "movfcsr2gr"):
        return "FCSR 读写"
    if op.startswith(("x86", "arm", "setx86", "setarm", "jiscr")) or op in ("movgr2scr", "movscr2gr"):
        return "LBT 标志"
    if op.startswith(("xv", "v")):
        return "LSX/LASX 向量"
    if op.startswith("f") or op.startswith(("movgr2fr", "movfr2gr", "movgr2frh", "movfrh2gr",
                                            "movfr2cf", "movcf2fr", "movgr2cf", "movcf2gr")):
        return "FP 标量"
    if op.startswith(("mul", "div", "mod")):
        return "整数乘除"
    if op in ("nop",):
        return "nop"
    if op in ("break", "syscall", "rdtime.d", "rdtimel.w", "rdtimeh.w", "cpucfg"):
        return "其他"
    return "整数运算/移动"


cls = [classify(t) for t in text]
mix = collections.defaultdict(collections.Counter)
prev = collections.defaultdict(collections.Counter)
mnemonic = collections.Counter()
per_key = collections.Counter()
for g, k, o in samples:
    c = cls[index[(k, o)]]
    mix[g][c] += 1
    mix["全部"][c] += 1
    p = cls[index[(k, o - 4)]]
    prev["全部"][p] += 1
    prev[g][p] += 1
    mnemonic[(text[index[(k, o)]] or "?").split()[0]] += 1
    per_key[k] += 1

groups = ["全部", "主线程", "Job 线程", "预加载", "渲染", "其他"]
classes = [c for c, _ in mix["全部"].most_common()]
n = {g: sum(mix[g].values()) for g in groups}
print("AOT 采样 %d 个（%s）" % (n["全部"], ", ".join("%s %d" % (k, v) for k, v in per_key.items())))
print("\n== 采样落点的宿主指令类别（各线程组内的百分比）")
print("  %-26s" % "" + "".join("%10s" % g for g in groups))
print("  %-26s" % "样本数" + "".join("%10d" % n[g] for g in groups))
for c in classes:
    print("  %-26s" % c + "".join("%9.1f%%" % (100 * mix[g][c] / n[g] if n[g] else 0) for g in groups))
print("\n== 采样落点前一条指令的类别（看延迟来源；skid 下更接近真正卡住的指令）")
for c in [c for c, _ in prev["全部"].most_common()]:
    print("  %-26s" % c + "".join("%9.1f%%" % (100 * prev[g][c] / n[g] if n[g] else 0) for g in groups))
print("\n== 最常见的助记符（全部）")
print("  " + ", ".join("%s %.1f%%" % (k, 100 * v / n["全部"]) for k, v in mnemonic.most_common(30)))
