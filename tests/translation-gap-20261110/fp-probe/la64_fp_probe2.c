// Second probe: sNaN priority and FMA NaN operand order, scalar and LSX.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static uint32_t fb(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static float bf(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
#define BIN_S(insn, a, b) ({ float r; __asm__ volatile(insn " %0, %1, %2" : "=f"(r) : "f"(a), "f"(b)); r; })
#define FMA_S(a, b, c) ({ float r; __asm__ volatile("fmadd.s %0, %1, %2, %3" : "=f"(r) : "f"(a), "f"(b), "f"(c)); r; })
int main(void) {
  float qa = bf(0x7fc00001), qb = bf(0x7fc00002), qc = bf(0x7fc00003);
  float sa = bf(0x7f800005), sb = bf(0x7f800006), sc = bf(0x7f800007), one = 1.0f, z = 0.0f, inf = bf(0x7f800000);
  printf("ARM expectation in []\n");
  printf("fadd qa+sb   -> %08x [7fc00006 sNaN priority]\n", fb(BIN_S("fadd.s", qa, sb)));
  printf("fadd sa+qb   -> %08x [7fc00005]\n", fb(BIN_S("fadd.s", sa, qb)));
  printf("fadd sa+sb   -> %08x [7fc00005]\n", fb(BIN_S("fadd.s", sa, sb)));
  printf("fmul qa*sb   -> %08x [7fc00006]\n", fb(BIN_S("fmul.s", qa, sb)));
  printf("fmax qa,sb   -> %08x [FMAXNM: 7fc00006]\n", fb(BIN_S("fmax.s", qa, sb)));
  printf("fdiv qa/qb   -> %08x [7fc00001]\n", fb(BIN_S("fdiv.s", qa, qb)));
  // ARM FMADD d = a + n*m, NaN order: addend(a), n, m.  LA fmadd.s fd = fj*fk + fa.
  printf("fma n=qa m=qb add=qc -> %08x [7fc00003 addend first]\n", fb(FMA_S(qa, qb, qc)));
  printf("fma n=qa m=1  add=1  -> %08x [7fc00001]\n", fb(FMA_S(qa, one, one)));
  printf("fma n=1  m=qb add=1  -> %08x [7fc00002]\n", fb(FMA_S(one, qb, one)));
  printf("fma n=qa m=qb add=1  -> %08x [7fc00001]\n", fb(FMA_S(qa, qb, one)));
  printf("fma n=qa m=1  add=sc -> %08x [7fc00007 sNaN priority]\n", fb(FMA_S(qa, one, sc)));
  printf("fma n=sa m=1  add=qc -> %08x [7fc00005]\n", fb(FMA_S(sa, one, qc)));
  printf("fma n=0 m=inf add=qc -> %08x [7fc00000 default NaN + IOC]\n", fb(FMA_S(z, inf, qc)));
  float v[4] = {0}, a4[4] = {bf(0x7fc00001), 1, bf(0x80000000), bf(0x7f800005)}, b4[4] = {1, bf(0x7fc00002), 0, bf(0x7fc00002)};
  __asm__ volatile("vld $vr0, %1, 0\n vld $vr1, %2, 0\n vfadd.s $vr2, $vr0, $vr1\n vst $vr2, %0, 0" :: "r"(v), "r"(a4), "r"(b4) : "memory");
  printf("vfadd lanes  -> %08x %08x %08x %08x [7fc00001 7fc00002 00000000 7fc00005]\n", fb(v[0]), fb(v[1]), fb(v[2]), fb(v[3]));
  __asm__ volatile("vld $vr0, %1, 0\n vld $vr1, %2, 0\n vfmax.s $vr2, $vr0, $vr1\n vst $vr2, %0, 0" :: "r"(v), "r"(a4), "r"(b4) : "memory");
  printf("vfmax lanes  -> %08x %08x %08x %08x [FMAXNM: 3f800000 3f800000 00000000 7fc00005]\n", fb(v[0]), fb(v[1]), fb(v[2]), fb(v[3]));
  return 0;
}
