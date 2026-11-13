// Latency of FP result clean-up and FP load sequences on the host core.
// Each case runs a loop-carried dependency chain through $vr1 (8 links per
// iteration); an integer addi chain calibrates nanoseconds per cycle.
// Build: gcc -O2 -mlsx fp_chain_latency.c -o fp_chain_latency
#include <stdint.h>
#include <stdio.h>
#include <time.h>

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}

#define N 20000000L
#define REP8(x) x x x x x x x x

// $vr1 accumulator, $vr2 addend, $vr6 = low-32 mask, $vr7 = low-64 mask,
// $t2 points at a 16-byte aligned buffer holding the current value.
#define SETUP                                      \
  "vxor.v $vr1, $vr1, $vr1\n"                      \
  "lu12i.w $t0, 0x3f800\n"                         \
  "vinsgr2vr.w $vr1, $t0, 0\n"                     \
  "vxor.v $vr2, $vr2, $vr2\n"                      \
  "lu12i.w $t0, 0x0d000\n"                         \
  "vinsgr2vr.w $vr2, $t0, 0\n"                     \
  "vxor.v $vr6, $vr6, $vr6\n"                      \
  "addi.w $t0, $zero, -1\n"                        \
  "vinsgr2vr.w $vr6, $t0, 0\n"                     \
  "vxor.v $vr7, $vr7, $vr7\n"                      \
  "vinsgr2vr.d $vr7, $t0, 0\n"

#define CASE(fn, body)                                                     \
  static double fn(void* buf) {                                           \
    long n = N;                                                            \
    double t0 = now();                                                     \
    __asm__ volatile(SETUP "move $t2, %1\n"                                \
                     "1:\n" REP8(body) "addi.d %0, %0, -1\n bnez %0, 1b\n" \
                     : "+r"(n)                                             \
                     : "r"(buf)                                            \
                     : "$t0", "$t1", "$t2", "$f1", "$f2", "$f3", "$f4",    \
                       "$f6", "$f7", "memory");                            \
    return (now() - t0) / (N * 8.0);                                       \
  }

// Calibration: one-cycle integer chain.
CASE(int_chain, "addi.d $t1, $t1, 1\n")

// Single precision: result must have bits 32..127 clear.
CASE(s_native, "fadd.s $f1, $f1, $f2\n")
CASE(s_current,
     "fadd.s $f3, $f1, $f2\n movfr2gr.d $t0, $f3\n bstrpick.d $t0, $t0, 31, 0\n"
     "vxor.v $vr3, $vr3, $vr3\n vinsgr2vr.d $vr3, $t0, 0\n vor.v $vr1, $vr3, $vr3\n")
CASE(s_current_nocopy,
     "fadd.s $f1, $f1, $f2\n movfr2gr.d $t0, $f1\n bstrpick.d $t0, $t0, 31, 0\n"
     "vxor.v $vr1, $vr1, $vr1\n vinsgr2vr.d $vr1, $t0, 0\n")
CASE(s_ins2, "fadd.s $f1, $f1, $f2\n vinsgr2vr.w $vr1, $zero, 1\n vinsgr2vr.d $vr1, $zero, 1\n")
CASE(s_shift, "fadd.s $f1, $f1, $f2\n vbsll.v $vr1, $vr1, 12\n vbsrl.v $vr1, $vr1, 12\n")
CASE(s_mask, "fadd.s $f1, $f1, $f2\n vand.v $vr1, $vr1, $vr6\n")
CASE(s_extrins, "fadd.s $f3, $f1, $f2\n vxor.v $vr1, $vr1, $vr1\n vextrins.w $vr1, $vr3, 0\n")
CASE(s_vector, "vfadd.s $vr1, $vr1, $vr2\n")
CASE(s_copy, "fadd.s $f3, $f1, $f2\n vor.v $vr1, $vr3, $vr3\n")

// Double precision: result must have bits 64..127 clear.
CASE(d_native, "fadd.d $f1, $f1, $f2\n")
CASE(d_current, "fadd.d $f3, $f1, $f2\n vinsgr2vr.d $vr3, $zero, 1\n vor.v $vr1, $vr3, $vr3\n")
CASE(d_ins, "fadd.d $f1, $f1, $f2\n vinsgr2vr.d $vr1, $zero, 1\n")
CASE(d_shift, "fadd.d $f1, $f1, $f2\n vbsll.v $vr1, $vr1, 8\n vbsrl.v $vr1, $vr1, 8\n")
CASE(d_mask, "fadd.d $f1, $f1, $f2\n vand.v $vr1, $vr1, $vr7\n")
CASE(d_vector, "vfadd.d $vr1, $vr1, $vr2\n")

// Load-to-use: store the chain value, reload it, then add (store-forwarding
// path is identical across cases, so only the reload sequence differs).
CASE(ld_s_current,
     "fst.s $f1, $t2, 0\n ld.wu $t1, $t2, 0\n vxor.v $vr1, $vr1, $vr1\n"
     "vinsgr2vr.d $vr1, $t1, 0\n fadd.s $f1, $f1, $f2\n")
CASE(ld_s_fld, "fst.s $f1, $t2, 0\n fld.s $f1, $t2, 0\n fadd.s $f1, $f1, $f2\n")
CASE(ld_s_fld_clean,
     "fst.s $f1, $t2, 0\n fld.s $f1, $t2, 0\n vinsgr2vr.w $vr1, $zero, 1\n"
     "vinsgr2vr.d $vr1, $zero, 1\n fadd.s $f1, $f1, $f2\n")
CASE(ld_s_repl, "fst.s $f1, $t2, 0\n vldrepl.w $vr1, $t2, 0\n vand.v $vr1, $vr1, $vr6\n fadd.s $f1, $f1, $f2\n")
CASE(ld_d_current,
     "fst.d $f1, $t2, 0\n ld.d $t1, $t2, 0\n vxor.v $vr1, $vr1, $vr1\n"
     "vinsgr2vr.d $vr1, $t1, 0\n fadd.d $f1, $f1, $f2\n")
CASE(ld_d_fld_clean, "fst.d $f1, $t2, 0\n fld.d $f1, $t2, 0\n vinsgr2vr.d $vr1, $zero, 1\n fadd.d $f1, $f1, $f2\n")
CASE(ld_d_repl, "fst.d $f1, $t2, 0\n vldrepl.d $vr1, $t2, 0\n vinsgr2vr.d $vr1, $zero, 1\n fadd.d $f1, $f1, $f2\n")

int main(void) {
  static uint64_t buf[4] __attribute__((aligned(16)));
  struct {
    const char* name;
    double (*fn)(void*);
  } cases[] = {
      {"int addi chain (1 cycle)", int_chain},
      {"S fadd.s alone", s_native},
      {"S current (gpr roundtrip + vor copy)", s_current},
      {"S current without copy", s_current_nocopy},
      {"S fadd.s + vinsgr2vr.w + vinsgr2vr.d", s_ins2},
      {"S fadd.s + vbsll/vbsrl 12", s_shift},
      {"S fadd.s + vand mask", s_mask},
      {"S fadd.s + vxor + vextrins.w", s_extrins},
      {"S vfadd.s (vector, clean inputs)", s_vector},
      {"S fadd.s + vor copy only", s_copy},
      {"D fadd.d alone", d_native},
      {"D current (vinsgr2vr.d zero + vor copy)", d_current},
      {"D fadd.d + vinsgr2vr.d zero", d_ins},
      {"D fadd.d + vbsll/vbsrl 8", d_shift},
      {"D fadd.d + vand mask", d_mask},
      {"D vfadd.d (vector, clean inputs)", d_vector},
      {"LS current st/ld.wu/vxor/vinsgr2vr/fadd", ld_s_current},
      {"LS fst/fld.s/fadd (no clean)", ld_s_fld},
      {"LS fst/fld.s/2x vinsgr2vr/fadd", ld_s_fld_clean},
      {"LS fst/vldrepl.w/vand/fadd", ld_s_repl},
      {"LD current st/ld.d/vxor/vinsgr2vr/fadd", ld_d_current},
      {"LD fst/fld.d/vinsgr2vr.d zero/fadd", ld_d_fld_clean},
      {"LD fst/vldrepl.d/vinsgr2vr.d zero/fadd", ld_d_repl},
  };
  const int count = sizeof(cases) / sizeof(cases[0]);
  double best[64];
  for (int i = 0; i < count; ++i) best[i] = 1e9;
  for (int round = 0; round < 5; ++round)
    for (int i = 0; i < count; ++i) {
      double t = cases[i].fn(buf);
      if (t < best[i]) best[i] = t;
    }
  const double cycle = best[0];
  printf("ns per cycle %.4f (%.2f GHz)\n", cycle, 1 / cycle);
  for (int i = 0; i < count; ++i)
    printf("%-44s %6.3f ns  %5.2f cycles/link\n", cases[i].name, best[i], best[i] / cycle);
  return 0;
}
