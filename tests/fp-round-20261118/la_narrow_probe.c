// vfcvt.s.d vs fcvt.s.d for NaN payloads and overflow, both lanes.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static void narrow(uint64_t lo, uint64_t hi) {
  uint64_t in[2] = {lo, hi};
  uint32_t vec[4], s0, s1, fv, fs;
  __asm__ volatile("movgr2fcsr $fcsr0, $zero\n\t"
                   "vld $vr0, %1, 0\n\t"
                   "vfcvt.s.d $vr2, $vr0, $vr0\n\t"
                   "vst $vr2, %0, 0\n\t"
                   : : "r"(vec), "r"(in) : "memory", "$f0", "$f2");
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(fv));
  __asm__ volatile("movgr2fcsr $fcsr0, $zero\n\t"
                   "movgr2fr.d $f0, %2\n\t"
                   "fcvt.s.d $f1, $f0\n\t"
                   "movfr2gr.s %0, $f1\n\t"
                   "movgr2fr.d $f0, %3\n\t"
                   "fcvt.s.d $f1, $f0\n\t"
                   "movfr2gr.s %1, $f1\n\t"
                   : "=r"(s0), "=r"(s1) : "r"(lo), "r"(hi) : "$f0", "$f1");
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(fs));
  printf("in %016llx %016llx  vfcvt %08x %08x %08x %08x (%02x)  fcvt %08x %08x (%02x)\n",
         (unsigned long long)lo, (unsigned long long)hi, vec[0], vec[1], vec[2], vec[3],
         (fv >> 16) & 0x1f, s0, s1, (fs >> 16) & 0x1f);
}

int main(void) {
  double big = -1e300, mid = -5.9e37, huge = 3.5e38;
  uint64_t b, m, h;
  memcpy(&b, &big, 8);
  memcpy(&m, &mid, 8);
  memcpy(&h, &huge, 8);
  narrow(0x7ff7ffffffffffffull, b);
  narrow(0x7ff0000000000001ull, m);
  narrow(0x7ff8000000000001ull, h);
  narrow(0xfff7ffffe0000000ull, 0x7ff4000000000123ull);
  return 0;
}
