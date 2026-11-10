// LoongArch64 FP semantics probe: prints raw host results for cases where
// ARM64 behaviour is known, to decide which guards a native fast path needs.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint32_t fb(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static float bf(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
static uint64_t db(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
static double bd(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }

#define BIN_S(insn, a, b) ({ float r; __asm__ volatile(insn " %0, %1, %2" : "=f"(r) : "f"(a), "f"(b)); r; })
#define BIN_D(insn, a, b) ({ double r; __asm__ volatile(insn " %0, %1, %2" : "=f"(r) : "f"(a), "f"(b)); r; })
static uint32_t fcsr(void) { uint32_t v; __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(v)); return v; }
static void clear_fcsr(void) { __asm__ volatile("movgr2fcsr $fcsr0, $zero"); }

static void bin_s(const char* name, const char* insn_name, float r, float a, float b) {
  printf("%-8s %-10s a=%08x b=%08x -> %08x\n", insn_name, name, fb(a), fb(b), fb(r));
}

int main(void) {
  const float qnan_a = bf(0x7fc00001), qnan_b = bf(0x7fc00002), snan = bf(0x7f800001);
  const float pz = 0.0f, nz = bf(0x80000000), one = 1.0f, inf = bf(0x7f800000);
  printf("== NaN propagation (ARM: first-operand qNaN payload kept; sNaN quieted, priority)\n");
  bin_s("qa+qb", "fadd.s", BIN_S("fadd.s", qnan_a, qnan_b), qnan_a, qnan_b);
  bin_s("1+qb", "fadd.s", BIN_S("fadd.s", one, qnan_b), one, qnan_b);
  bin_s("qa+sNaN", "fadd.s", BIN_S("fadd.s", qnan_a, snan), qnan_a, snan);
  bin_s("inf-inf", "fsub.s", BIN_S("fsub.s", inf, inf), inf, inf);
  bin_s("0*inf", "fmul.s", BIN_S("fmul.s", pz, inf), pz, inf);
  printf("== fmax/fmin signed zero and NaN (ARM FMAXNM(+0,-0)=+0, FMINNM=-0; FMAXNM(qNaN,1)=1; FMAX(qNaN,1)=qNaN)\n");
  bin_s("+0,-0", "fmax.s", BIN_S("fmax.s", pz, nz), pz, nz);
  bin_s("-0,+0", "fmax.s", BIN_S("fmax.s", nz, pz), nz, pz);
  bin_s("+0,-0", "fmin.s", BIN_S("fmin.s", pz, nz), pz, nz);
  bin_s("-0,+0", "fmin.s", BIN_S("fmin.s", nz, pz), nz, pz);
  bin_s("qNaN,1", "fmax.s", BIN_S("fmax.s", qnan_a, one), qnan_a, one);
  bin_s("sNaN,1", "fmax.s", BIN_S("fmax.s", snan, one), snan, one);
  bin_s("qa,qb", "fmax.s", BIN_S("fmax.s", qnan_a, qnan_b), qnan_a, qnan_b);
  printf("== ftintrz.w.s / ftintrz.l.d out of range (ARM FCVTZS saturates, NaN -> 0)\n");
  float cases[] = {3e9f, -3e9f, bf(0x7fc00000), inf, bf(0xff800000)};
  for (unsigned i = 0; i < 5; ++i) {
    float r; int32_t v;
    clear_fcsr();
    __asm__ volatile("ftintrz.w.s %0, %1" : "=f"(r) : "f"(cases[i]));
    memcpy(&v, &r, 4);
    printf("ftintrz.w.s in=%08x -> %08x fcsr=%08x\n", fb(cases[i]), (uint32_t)v, fcsr());
  }
  double dcases[] = {1e19, -1e19, bd(0x7ff8000000000000ull)};
  for (unsigned i = 0; i < 3; ++i) {
    double r; int64_t v;
    __asm__ volatile("ftintrz.l.d %0, %1" : "=f"(r) : "f"(dcases[i]));
    memcpy(&v, &r, 8);
    printf("ftintrz.l.d in=%016llx -> %016llx\n", (unsigned long long)db(dcases[i]), (unsigned long long)v);
  }
  printf("== tininess: smallest-normal boundary result and FCSR flags\n");
  clear_fcsr();
  float tiny = BIN_S("fmul.s", bf(0x00ffffff), bf(0x3f800001));
  printf("fmul.s 0x00ffffff*0x3f800001 -> %08x fcsr=%08x (cause bits 24..28: I U O Z V)\n", fb(tiny), fcsr());
  clear_fcsr();
  float sub = BIN_S("fmul.s", bf(0x00800000), bf(0x3f000000));
  printf("fmul.s minnormal*0.5 -> %08x fcsr=%08x\n", fb(sub), fcsr());
  printf("== subnormal arithmetic is IEEE (no FTZ): \n");
  float s2 = BIN_S("fadd.s", bf(0x00000001), bf(0x00000001));
  printf("fadd.s denorm+denorm -> %08x (expect 00000002)\n", fb(s2));
  printf("== LSX vfmax.s lanes (+0,-0),(qNaN,1)\n");
  return 0;
}
