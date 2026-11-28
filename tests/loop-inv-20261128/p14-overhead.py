#!/usr/bin/env python3
"""Where generated code spends its samples, by kind of host instruction (dev
box). Reads p14-prof.py captures like p14-funcs.py: the samples in JIT
regions and AOT units are mapped to their dumped code, disassembled, and each
instruction is put in one class. Sequences are recognized in code order:

  flag_set    the LBT operation of a flag-setting guest instruction
              (x86sub/x86add/armsub/armadd/...)
  flag_mat    armmfflag and the bstrpick/xori that turn LBT flags into a
              guest NZCV value in a GPR
  flag_cond   setarmj (a condition from LBT flags)
  nop         ori $zero, $zero, 0: the slot each forward conditional branch
              reserves for relaxation
  sanitize    bstrpick.d $t0, X, 55, 0 before a guest memory access
  fp_upper    vxor.v X, X, X and the vinsgr2vr/vextrins into X that follows:
              zeroing the upper half of a scalar FP result or load
  fpcr_check  bnez/beqz $s6 (FPCR special-mode test)
  poll        the pending-signal check of a back edge (ld.bu $t0, $s8, ...;
              addi.d $t1, $zero, 2; beq $t0, $t1)
  move        register-to-register moves
  stack       loads and stores relative to $sp (spill slots)
  state       loads and stores relative to $s8 (ThreadState homes)
  zext32      bstrpick.d X, Y, 31, 0 (32-bit results)
  const       constants (addi.d/ori from $zero, lu12i.w, lu32i.d, lu52i.d)
  fp_gpr      movgr2fr/movfr2gr transfers
  other       everything else (the guest's own work, branches)

usage: p14-overhead.py GUEST_BINARY LABEL=CAPTURE[:STORE]..."""
import bisect
import collections
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

binary, specs = sys.argv[1], sys.argv[2:]
name = os.path.basename(binary)
UNIT = struct.Struct("<6Q8I32s")
REGION = re.compile(r"(.*)_(\w+)_la64_0x([0-9a-f]+)\+(\d+)$")
CLASSES = ["flag_set", "flag_mat", "flag_cond", "nop", "sanitize", "fp_upper", "fpcr_check",
           "poll", "move", "stack", "state", "zext32", "const", "fp_gpr", "other"]


def spans_of(capture, store):
    info = json.load(open(capture + "/regions.json"))
    base = None
    for line in open(capture + "/maps.txt"):
        fields = line.split()
        if len(fields) >= 6 and fields[5].endswith("/" + name):
            begin = int(fields[0].split("-")[0], 16) - int(fields[2], 16)
            base = begin if base is None else min(base, begin)
    spans = []
    for r in info["regions"]:
        if r["name"].startswith("aot:"):
            if not store:
                continue
            artifact, map_offset = r["name"][4:].split("@")
            data = open(os.path.join(store, artifact), "rb").read()
            index_offset, count, chunks_offset = struct.unpack_from("<QQQ", data, 16)
            chunks = [struct.unpack_from("<Q", data, chunks_offset + 32 * i)[0]
                      for i in range(struct.unpack_from("<Q", data, 40)[0])]
            for i in range(count):
                u = UNIT.unpack_from(data, index_offset + i * UNIT.size)
                start = r["start"] + chunks[u[5]] + u[8] - int(map_offset, 16)
                if r["start"] <= start < r["start"] + r["size"]:
                    spans.append((start, start + u[9], r, "aot unit 0x%x+%d" % (u[1], u[7])))
            continue
        m = REGION.match(r["name"])
        if not m:
            continue
        guest = int(m.group(3), 16)
        label = "%s region 0x%x+%s" % (m.group(2), guest - (base or 0), m.group(4))
        spans.append((r["start"], r["start"] + r["size"], r, label))
    spans.sort(key=lambda s: s[0])
    return spans


def disassemble(code):
    with tempfile.TemporaryDirectory() as d:
        open(d + "/code.bin", "wb").write(code)
        subprocess.run(["llvm-objcopy-20", "-I", "binary", "-O", "elf64-loongarch",
                        "--rename-section", ".data=.text,code", d + "/code.bin", d + "/code.o"],
                       check=True)
        text = subprocess.run(["llvm-objdump-20", "-d", "--no-show-raw-insn", d + "/code.o"],
                              capture_output=True, text=True, check=True).stdout
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+(\S+)\s*(.*)", line)
        if m:
            ops = [o.strip() for o in m.group(3).split("#")[0].split("<")[0].split(",")]
            out.append((int(m.group(1), 16), m.group(2), [o for o in ops if o]))
    return out


MEMORY = re.compile(r"^(ld|st|fld|fst|vld|vst|ldptr|stptr)\.")


def classify(insns):
    """Yields (offset, class) in order."""
    flag_reg = upper_reg = None
    poll = 0
    for at, op, ops in insns:
        cls = "other"
        if op in ("nop",) or (op == "ori" and ops == ["$zero", "$zero", "0"]):
            cls = "nop"
        elif op.startswith(("x86", "arm")) and op != "armmfflag":
            cls = "flag_set"
        elif op == "armmfflag":
            cls, flag_reg = "flag_mat", ops[0]
        elif flag_reg and ops[:1] == [flag_reg] and (
                (op == "bstrpick.d" and ops[1] == flag_reg) or
                (op == "xori" and ops[1] == flag_reg)):
            cls = "flag_mat"
        elif op == "setarmj":
            cls = "flag_cond"
        elif op == "bstrpick.d" and ops[0] == "$t0" and ops[2:] == ["55", "0"]:
            cls = "sanitize"
        elif op == "vxor.v" and len(ops) == 3 and ops[0] == ops[1] == ops[2]:
            cls, upper_reg = "fp_upper", ops[0]
        elif upper_reg and op in ("vinsgr2vr.d", "vextrins.d", "vinsgr2vr.w", "vextrins.w") \
                and ops[0] == upper_reg:
            cls = "fp_upper"
        elif op in ("bnez", "beqz") and ops[:1] == ["$s6"]:
            cls = "fpcr_check"
        elif op == "ld.bu" and ops[:2] == ["$t0", "$s8"]:
            cls, poll = "poll", 1
        elif poll == 1 and op == "addi.d" and ops == ["$t1", "$zero", "2"]:
            cls, poll = "poll", 2
        elif poll == 2 and op == "beq" and ops[:2] == ["$t0", "$t1"]:
            cls = "poll"
        elif op == "move" or (op == "or" and len(ops) == 3 and ops[2] == "$zero"):
            cls = "move"
        elif MEMORY.match(op) and len(ops) >= 2 and ops[1] == "$sp":
            cls = "stack"
        elif MEMORY.match(op) and len(ops) >= 2 and ops[1] == "$s8":
            cls = "state"
        elif op == "bstrpick.d" and ops[2:] == ["31", "0"]:
            cls = "zext32"
        elif (op in ("addi.d", "addi.w", "ori") and ops[1:2] == ["$zero"]) or \
                op in ("lu12i.w", "lu32i.d", "lu52i.d"):
            cls = "const"
        elif op in ("movgr2fr.d", "movgr2fr.w", "movfr2gr.d", "movfr2gr.s"):
            cls = "fp_gpr"
        if cls != "flag_mat":
            flag_reg = None
        if cls != "fp_upper":
            upper_reg = None
        if cls != "poll":
            poll = 0
        yield at, cls


print("%-30s %8s %7s  " % ("capture", "samples", "gen%") +
      " ".join("%10s" % c for c in CLASSES))
for spec in specs:
    label, _, rest = spec.partition("=")
    capture, _, store = rest.partition(":")
    spans = spans_of(capture, store)
    starts = [s[0] for s in spans]
    per_ip, total, generated = collections.Counter(), 0, 0
    for line in open(capture + "/samples.txt"):
        parts = line.split(None, 1)
        if not parts:
            continue
        total += 1
        ip = int(parts[0], 16)
        i = bisect.bisect_right(starts, ip) - 1
        if i >= 0 and ip < spans[i][1]:
            per_ip[ip] += 1
            generated += 1
    blob = open(capture + "/code.bin", "rb").read()
    by = collections.Counter()
    hot = set(bisect.bisect_right(starts, ip) - 1 for ip in per_ip)
    for i in sorted(hot):
        start, end, r, _ = spans[i]
        if r.get("offset") is None:
            continue
        code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
        for at, cls in classify(disassemble(code)):
            by[cls] += per_ip.get(start + at, 0)
    counted = sum(by.values())
    print("%-30s %8d %6.1f%%  " % (label, counted, 100.0 * generated / max(total, 1)) +
          " ".join("%9.1f%%" % (100.0 * by[c] / max(counted, 1)) for c in CLASSES))
