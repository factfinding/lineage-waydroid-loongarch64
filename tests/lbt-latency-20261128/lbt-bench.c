// Host microbenchmark (LoongArch64, run natively on the device host as root):
// latency and throughput of the LBT flag instructions and of the GPR/FPR/LSX
// transfers the unified backend emits, in core cycles (perf_event cycles,
// user space only), to check the LA664 numbers of the unofficial intrinsics
// guide (jia.je/unofficial-loongarch-intrinsics-guide/latency_throughput/)
// and to compare loop shapes for compare-and-branch. LBT instructions are
// written as .word with the encodings of assembler/.../loongarch64.h.
//
// build: gcc -O2 -o lbt-bench lbt-bench.c
// run:   taskset -c 5 ./lbt-bench
#include <linux/perf_event.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>

// Register numbers: t0..t8 = r12..r20, a0..a7 = r4..r11.
#define X86SUB_D(rj, rk) ".word 0x003f000b | (" #rj " << 5) | (" #rk " << 10)\n"
#define ARMSUB_W(rj, rk) ".word 0x0037801e | (" #rj " << 5) | (" #rk " << 10)\n"
#define ARMMFFLAG(rd) ".word 0x005c0040 | (0x39 << 10) | " #rd "\n"
#define SETARMJ(rd, cc) ".word 0x0036c000 | (" #cc " << 10) | " #rd "\n"

static int cycles_fd = -1, insns_fd = -1;

static int open_counter(uint64_t config) {
  struct perf_event_attr pe;
  memset(&pe, 0, sizeof(pe));
  pe.type = PERF_TYPE_HARDWARE;
  pe.size = sizeof(pe);
  pe.config = config;
  pe.disabled = 1;
  pe.exclude_kernel = 1;
  pe.exclude_hv = 1;
  return syscall(__NR_perf_event_open, &pe, 0, -1, -1, 0);
}

typedef void (*Body)(long);
enum { kIterations = 1 << 20, kUnroll = 16 };

static double measure(Body body, double* ipc) {
  double best = 1e30, best_ipc = 0;
  for (int round = 0; round < 7; ++round) {
    uint64_t cycles = 0, insns = 0;
    ioctl(cycles_fd, PERF_EVENT_IOC_RESET, 0);
    ioctl(insns_fd, PERF_EVENT_IOC_RESET, 0);
    ioctl(cycles_fd, PERF_EVENT_IOC_ENABLE, 0);
    ioctl(insns_fd, PERF_EVENT_IOC_ENABLE, 0);
    body(kIterations);
    ioctl(cycles_fd, PERF_EVENT_IOC_DISABLE, 0);
    ioctl(insns_fd, PERF_EVENT_IOC_DISABLE, 0);
    if (read(cycles_fd, &cycles, 8) != 8 || read(insns_fd, &insns, 8) != 8) return -1;
    double per = (double)cycles / kIterations;
    if (per < best) {
      best = per;
      best_ipc = (double)insns / cycles;
    }
  }
  *ipc = best_ipc;
  return best;
}

#define LOOP(name, setup, body)                                                 \
  static void name(long n) {                                                    \
    static uint64_t memory[2];                                                  \
    memory[0] = (uint64_t)memory;                                               \
    memory[1] = 0;                                                              \
    asm volatile("move $a0, %1\n"                                               \
                 "move $t8, %0\n" setup                                         \
                 "1:\n"                                                         \
                 ".rept 16\n" body ".endr\n"                                    \
                 "addi.d $t8, $t8, -1\n"                                        \
                 "bnez $t8, 1b\n"                                               \
                 :                                                              \
                 : "r"(n), "r"(memory)                                          \
                 : "$a0", "$a1", "$a2", "$a3", "$a4", "$a5", "$a6", "$a7",      \
                   "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7",      \
                   "$t8", "$f0", "$f1", "$f2", "$f3", "$f4", "$fcc0", "memory");      \
  }

#define SET \
  "addi.d $t1, $zero, 3\naddi.d $t2, $zero, 5\naddi.d $t0, $zero, 7\naddi.d $a4, $zero, -2\n"

// Latency chains (one copy of the body per step).
LOOP(lat_add, SET, "add.d $t0, $t0, $t1\n")
LOOP(lat_x86sub_mfflag, SET, X86SUB_D(12, 13) ARMMFFLAG(12))
LOOP(lat_armsub_mfflag, SET, ARMSUB_W(12, 13) ARMMFFLAG(12))
LOOP(lat_x86sub_setarmj, SET, X86SUB_D(12, 13) SETARMJ(12, 0))
LOOP(lat_ins_pick, SET "vxor.v $vr0, $vr0, $vr0\n",
     "vinsgr2vr.d $vr0, $t0, 0\nvpickve2gr.d $t0, $vr0, 0\n")
LOOP(lat_movgr_movfr, SET, "movgr2fr.d $f0, $t0\nmovfr2gr.d $t0, $f0\n")
LOOP(lat_extrins, SET "vxor.v $vr0, $vr0, $vr0\n", "vextrins.d $vr0, $vr0, 0x10\n")
LOOP(lat_vfadd, SET "vxor.v $vr0, $vr0, $vr0\n", "vfadd.d $vr0, $vr0, $vr0\n")
LOOP(lat_fadd, SET "movgr2fr.d $f0, $zero\n", "fadd.d $f0, $f0, $f0\n")
// Load to use, chasing a pointer that points to itself.
LOOP(lat_ld, "", "ld.d $a0, $a0, 0\n")
LOOP(lat_fld_movfr, "", "fld.d $f0, $a0, 0\nmovfr2gr.d $a0, $f0\n")
LOOP(lat_ld_ins_pick, "vxor.v $vr1, $vr1, $vr1\n",
     "ld.d $t1, $a0, 0\nvxor.v $vr1, $vr1, $vr1\nvinsgr2vr.d $vr1, $t1, 0\n"
     "vpickve2gr.d $a0, $vr1, 0\n")
LOOP(lat_fld_extrins_pick, "vxor.v $vr1, $vr1, $vr1\n",
     "fld.d $f0, $a0, 0\nvxor.v $vr1, $vr1, $vr1\nvextrins.d $vr1, $vr0, 0\n"
     "vpickve2gr.d $a0, $vr1, 0\n")
LOOP(lat_fld_ins0_pick, "",
     "fld.d $f0, $a0, 0\nvinsgr2vr.d $vr0, $zero, 1\nvpickve2gr.d $a0, $vr0, 0\n")
// Throughput: independent copies.
LOOP(tp_sub, SET,
     "sub.d $a1, $t1, $t2\nsub.d $a2, $t1, $t2\nsub.d $a3, $t1, $t2\nsub.d $a4, $t1, $t2\n")
LOOP(tp_x86sub, SET, X86SUB_D(13, 14) X86SUB_D(14, 13) X86SUB_D(13, 14) X86SUB_D(14, 13))
LOOP(tp_armsub, SET, ARMSUB_W(13, 14) ARMSUB_W(14, 13) ARMSUB_W(13, 14) ARMSUB_W(14, 13))
LOOP(tp_mfflag, SET, ARMMFFLAG(5) ARMMFFLAG(6) ARMMFFLAG(7) ARMMFFLAG(8))
LOOP(tp_setarmj, SET, SETARMJ(5, 0) SETARMJ(6, 1) SETARMJ(7, 2) SETARMJ(8, 3))
LOOP(tp_ins, SET,
     "vinsgr2vr.d $vr0, $t1, 0\nvinsgr2vr.d $vr1, $t1, 0\nvinsgr2vr.d $vr2, $t1, 0\n"
     "vinsgr2vr.d $vr3, $t1, 0\n")
LOOP(tp_extrins, SET,
     "vextrins.d $vr0, $vr4, 0\nvextrins.d $vr1, $vr4, 0\nvextrins.d $vr2, $vr4, 0\n"
     "vextrins.d $vr3, $vr4, 0\n")
// Compare-and-branch shapes, one guest `subs x, x, #1; b.ne` per copy; the
// branch is never taken (falls through to the next copy).
#define FALL "2:\n"
LOOP(cb_current, SET "addi.d $a3, $zero, -1\n",
     "addi.d $t1, $zero, 1\n" X86SUB_D(7, 13) ARMMFFLAG(9) "bstrpick.d $a5, $a5, 31, 28\n"
     "xori $a5, $a5, 2\naddi.d $a3, $a3, -1\n" SETARMJ(10, 0) "bne $a6, $zero, 2f\n"
     "ori $zero, $zero, 0\n" FALL)
LOOP(cb_eflags, SET "addi.d $a3, $zero, -1\n",
     "addi.d $t1, $zero, 1\n" X86SUB_D(7, 13) "addi.d $a3, $a3, -1\n" SETARMJ(10, 0)
     "bnez $a6, 2f\n" FALL)
LOOP(cb_hybrid, SET "addi.d $a3, $zero, -1\n",
     "addi.d $t1, $zero, 1\n" X86SUB_D(7, 13) "addi.d $a3, $a3, -1\n"
     "beqz $a3, 2f\n" FALL)
LOOP(cb_native, SET "addi.d $a3, $zero, -1\n", "addi.d $a3, $a3, -1\nbeqz $a3, 2f\n" FALL)
// Two compares per step, as in the lzma byte loop.
LOOP(cb2_current, SET "addi.d $a3, $zero, -1\n",
     ARMSUB_W(7, 13) ARMMFFLAG(9) "bstrpick.d $a5, $a5, 31, 28\nxori $a5, $a5, 2\n"
     "bstrpick.d $a5, $a5, 31, 0\n" SETARMJ(10, 0) "bne $a6, $zero, 2f\nori $zero, $zero, 0\n"
     ARMSUB_W(8, 14) ARMMFFLAG(9) "bstrpick.d $a5, $a5, 31, 28\nxori $a5, $a5, 2\n"
     "bstrpick.d $a5, $a5, 31, 0\n" SETARMJ(10, 0) "bne $a6, $zero, 2f\nori $zero, $zero, 0\n" FALL)
LOOP(cb2_eflags, SET "addi.d $a3, $zero, -1\n",
     ARMSUB_W(7, 13) SETARMJ(10, 0) "bnez $a6, 2f\n" ARMSUB_W(8, 14) SETARMJ(10, 0)
     "bnez $a6, 2f\n" FALL)
LOOP(cb2_hybrid, SET "addi.d $a3, $zero, -1\n",
     ARMSUB_W(7, 13) "beq $a3, $t1, 2f\n" ARMSUB_W(8, 14) "beq $a4, $t2, 2f\n" FALL)
LOOP(cb2_native, SET "addi.d $a3, $zero, -1\n", "beq $a3, $t1, 2f\nbeq $a4, $t2, 2f\n" FALL)

struct Test {
  const char* name;
  Body body;
  int per_copy;  // Divide the cycles of one copy by this (chains: steps).
};

int main(void) {
  cycles_fd = open_counter(PERF_COUNT_HW_CPU_CYCLES);
  insns_fd = open_counter(PERF_COUNT_HW_INSTRUCTIONS);
  if (cycles_fd < 0 || insns_fd < 0) {
    perror("perf_event_open");
    return 1;
  }
  const struct Test tests[] = {
      {"lat add.d", lat_add, 1},
      {"lat x86sub.d->armmfflag", lat_x86sub_mfflag, 1},
      {"lat armsub.w->armmfflag", lat_armsub_mfflag, 1},
      {"lat x86sub.d->setarmj", lat_x86sub_setarmj, 1},
      {"lat vinsgr2vr.d->vpickve2gr.d", lat_ins_pick, 1},
      {"lat movgr2fr.d->movfr2gr.d", lat_movgr_movfr, 1},
      {"lat vextrins.d", lat_extrins, 1},
      {"lat vfadd.d", lat_vfadd, 1},
      {"lat fadd.d", lat_fadd, 1},
      {"lat ld.d chase", lat_ld, 1},
      {"lat fld.d->movfr2gr.d chase", lat_fld_movfr, 1},
      {"lat ld.d->vxor+vinsgr2vr->vpickve2gr", lat_ld_ins_pick, 1},
      {"lat fld.d->vxor+vextrins->vpickve2gr", lat_fld_extrins_pick, 1},
      {"lat fld.d->vinsgr2vr(zero,1)->vpickve2gr", lat_fld_ins0_pick, 1},
      {"tp sub.d (per insn)", tp_sub, 4},
      {"tp x86sub.d (per insn)", tp_x86sub, 4},
      {"tp armsub.w (per insn)", tp_armsub, 4},
      {"tp armmfflag (per insn)", tp_mfflag, 4},
      {"tp setarmj (per insn)", tp_setarmj, 4},
      {"tp vinsgr2vr.d (per insn)", tp_ins, 4},
      {"tp vextrins.d (per insn)", tp_extrins, 4},
      {"cmp+b.cond current (9 insns)", cb_current, 1},
      {"cmp+b.cond eflags (5 insns)", cb_eflags, 1},
      {"cmp+b.cond hybrid (4 insns)", cb_hybrid, 1},
      {"cmp+b.cond native (2 insns)", cb_native, 1},
      {"2x cmp+b.cond current (16 insns)", cb2_current, 1},
      {"2x cmp+b.cond eflags (6 insns)", cb2_eflags, 1},
      {"2x cmp+b.cond hybrid (4 insns)", cb2_hybrid, 1},
      {"2x cmp+b.cond native (2 insns)", cb2_native, 1},
  };
  for (unsigned i = 0; i < sizeof(tests) / sizeof(tests[0]); ++i) {
    double ipc;
    double per_iteration = measure(tests[i].body, &ipc);
    printf("%-44s %6.2f cycles  (IPC %.2f)\n", tests[i].name,
           per_iteration / kUnroll / tests[i].per_copy, ipc);
  }
  return 0;
}
