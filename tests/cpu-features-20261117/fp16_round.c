// Prints FP16 results under every FPCR rounding mode for an exact offline
// comparison (fp16_check.py): fadd/fmul .8h on random halves, FCVT H from
// random floats and doubles. Lines: "<op> <mode> <inputs...> <result>" in hex.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint64_t g_rng = 0x2545F4914F6CDD1DULL;
static uint64_t next(void) {
  g_rng ^= g_rng << 13;
  g_rng ^= g_rng >> 7;
  g_rng ^= g_rng << 17;
  return g_rng;
}
static uint16_t rnd_half(void) {
  uint16_t h = (uint16_t)next();
  if ((h & 0x7c00) == 0x7c00) h &= 0xbfff;  // no Inf/NaN inputs
  return h;
}
static void set_mode(unsigned mode) {
  uint64_t fpcr = (uint64_t)mode << 22;
  __asm__ volatile("msr fpcr, %0" ::"r"(fpcr));
}

int main(void) {
  for (unsigned mode = 0; mode < 4; ++mode) {
    for (int n = 0; n < 400; ++n) {
      uint16_t a[8], b[8], s[8], p[8];
      for (int i = 0; i < 8; ++i) {
        a[i] = rnd_half();
        b[i] = rnd_half();
      }
      set_mode(mode);
      __asm__ volatile("ld1 {v1.8h}, [%2]\n ld1 {v2.8h}, [%3]\n fadd v0.8h, v1.8h, v2.8h\n st1 {v0.8h}, [%0]\n"
                       "fmul v3.8h, v1.8h, v2.8h\n st1 {v3.8h}, [%1]"
                       : : "r"(s), "r"(p), "r"(a), "r"(b) : "v0", "v1", "v2", "v3", "memory");
      set_mode(0);
      for (int i = 0; i < 8; ++i) {
        printf("add %u %04x %04x %04x\n", mode, a[i], b[i], s[i]);
        printf("mul %u %04x %04x %04x\n", mode, a[i], b[i], p[i]);
      }
      uint32_t f = (uint32_t)next();
      if (n % 3 == 0) f = (f & 0x807fffffu) | ((uint32_t)(100 + next() % 50) << 23);  // near FP16 range
      uint64_t d = next();
      if (n % 3 == 0) d = (d & 0x800fffffffffffffULL) | ((uint64_t)(1000 + next() % 50) << 52);
      uint16_t hf, hd;
      set_mode(mode);
      __asm__ volatile("fmov s1, %w2\n fcvt h0, s1\n str h0, [%0]\n fmov d2, %3\n fcvt h3, d2\n str h3, [%1]"
                       : : "r"(&hf), "r"(&hd), "r"(f), "r"(d) : "v0", "v1", "v2", "v3", "memory");
      set_mode(0);
      printf("cvts %u %08x %04x\n", mode, f, hf);
      printf("cvtd %u %016llx %04x\n", mode, (unsigned long long)d, hd);
    }
  }
  return 0;
}
