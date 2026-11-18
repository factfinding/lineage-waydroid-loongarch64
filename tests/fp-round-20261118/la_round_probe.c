// LoongArch semantics of vfrint* (and frint) for the inputs ARM FRINT*
// treats specially: result bits and FCSR Cause/Flags. Native LA64 program.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint32_t fcsr(void) {
  uint32_t v;
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(v));
  return v;
}
static void clear(void) { __asm__ volatile("movgr2fcsr $fcsr0, $zero" ::: "memory"); }

#define VOP(name, insn)                                                     \
  static uint32_t name(uint32_t x, uint32_t* flags) {                       \
    uint32_t r;                                                             \
    clear();                                                                \
    __asm__ volatile("vxor.v $vr0, $vr0, $vr0\n\t"                          \
                     "vinsgr2vr.w $vr0, %1, 0\n\t" insn " $vr1, $vr0\n\t"    \
                     "vpickve2gr.w %0, $vr1, 0"                              \
                     : "=r"(r)                                              \
                     : "r"(x)                                               \
                     : "$f0", "$f1", "memory");                             \
    *flags = fcsr();                                                        \
    return r;                                                               \
  }
VOP(rne, "vfrintrne.s")
VOP(rz, "vfrintrz.s")
VOP(rp, "vfrintrp.s")
VOP(rm, "vfrintrm.s")
VOP(cur, "vfrint.s")
VOP(tz, "vftintrz.w.s")
VOP(tne, "vftintrne.w.s")

static uint32_t f2u(float f) {
  uint32_t u;
  memcpy(&u, &f, 4);
  return u;
}

int main(void) {
  const uint32_t in[] = {f2u(1.5f),  f2u(2.5f),  f2u(-0.5f), f2u(0.3f),  f2u(-2.7f),
                         f2u(1e30f), f2u(3.0f),  0x80000000, 0x00000001, 0x7f800000,
                         0xff800000, 0x7fc00001, 0x7f800001, 0xffa00000, f2u(-1e10f)};
  struct {
    const char* name;
    uint32_t (*fn)(uint32_t, uint32_t*);
  } ops[] = {{"vfrintrne", rne}, {"vfrintrz", rz},   {"vfrintrp", rp}, {"vfrintrm", rm},
             {"vfrint", cur},    {"vftintrz", tz}, {"vftintrne", tne}};
  // FCSR Cause bits 24..28 = I U O Z V (bit 24 inexact .. 28 invalid).
  for (unsigned o = 0; o < sizeof(ops) / sizeof(ops[0]); ++o) {
    printf("%s\n", ops[o].name);
    for (unsigned i = 0; i < sizeof(in) / sizeof(in[0]); ++i) {
      uint32_t flags;
      uint32_t r = ops[o].fn(in[i], &flags);
      printf("  in %08x -> %08x  cause %02x flags %02x\n", in[i], r, (flags >> 24) & 0x1f,
             (flags >> 16) & 0x1f);
    }
  }
  return 0;
}
