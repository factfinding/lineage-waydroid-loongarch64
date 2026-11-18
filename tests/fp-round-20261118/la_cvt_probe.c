// Operand order of vfcvt.s.d and vpackev.d, and vfcvtl/vfcvth.d.s results.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct { uint64_t lo, hi; } v128;

int main(void) {
  double a[2] = {1.5, 2.5}, b[2] = {-3.25, 1e300};
  v128 va, vb, r;
  memcpy(&va, a, 16);
  memcpy(&vb, b, 16);
  uint32_t fcsr;
  __asm__ volatile("movgr2fcsr $fcsr0, $zero\n\t"
                   "vld $vr0, %1, 0\n\t"
                   "vld $vr1, %2, 0\n\t"
                   "vfcvt.s.d $vr2, $vr0, $vr1\n\t"
                   "vst $vr2, %0, 0\n\t"
                   "movfcsr2gr %3, $fcsr0"
                   : : "r"(&r), "r"(&va), "r"(&vb), "r"(0) : "memory", "$f0", "$f1", "$f2");
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(fcsr));
  float f[4];
  memcpy(f, &r, 16);
  printf("vfcvt.s.d vd, vj={1.5,2.5}, vk={-3.25,1e300}: %g %g %g %g fcsr=%08x\n", f[0], f[1], f[2],
         f[3], fcsr);
  __asm__ volatile("vld $vr0, %1, 0\n\t"
                   "vld $vr1, %2, 0\n\t"
                   "vpackev.d $vr2, $vr0, $vr1\n\t"
                   "vst $vr2, %0, 0"
                   : : "r"(&r), "r"(&va), "r"(&vb) : "memory", "$f0", "$f1", "$f2");
  double d[2];
  memcpy(d, &r, 16);
  printf("vpackev.d vd, vj={1.5,2.5}, vk={-3.25,1e300}: %g %g\n", d[0], d[1]);
  float s[4] = {1.0f, 2.0f, 3.0f, 4.0f};
  v128 vs;
  memcpy(&vs, s, 16);
  __asm__ volatile("vld $vr0, %1, 0\n\t"
                   "vfcvtl.d.s $vr2, $vr0\n\t"
                   "vst $vr2, %0, 0"
                   : : "r"(&r), "r"(&vs) : "memory", "$f0", "$f2");
  memcpy(d, &r, 16);
  printf("vfcvtl.d.s {1,2,3,4}: %g %g\n", d[0], d[1]);
  __asm__ volatile("vld $vr0, %1, 0\n\t"
                   "vfcvth.d.s $vr2, $vr0\n\t"
                   "vst $vr2, %0, 0"
                   : : "r"(&r), "r"(&vs) : "memory", "$f0", "$f2");
  memcpy(d, &r, 16);
  printf("vfcvth.d.s {1,2,3,4}: %g %g\n", d[0], d[1]);
  // NaN payloads: double sNaN/qNaN with payload -> single, and back.
  uint64_t nans[2] = {0x7ff4000000000123ull, 0xfff8000020000000ull};
  memcpy(&va, nans, 16);
  __asm__ volatile("movgr2fcsr $fcsr0, $zero\n\t"
                   "vld $vr0, %1, 0\n\t"
                   "vfcvt.s.d $vr2, $vr0, $vr0\n\t"
                   "vst $vr2, %0, 0"
                   : : "r"(&r), "r"(&va) : "memory", "$f0", "$f2");
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(fcsr));
  uint32_t w[4];
  memcpy(w, &r, 16);
  printf("vfcvt.s.d NaN: %08x %08x %08x %08x fcsr=%08x\n", w[0], w[1], w[2], w[3], fcsr);
  uint32_t snans[4] = {0x7fa00123u, 0xffc00001u, 0x00000001u, 0x7f800000u};
  memcpy(&vs, snans, 16);
  __asm__ volatile("movgr2fcsr $fcsr0, $zero\n\t"
                   "vld $vr0, %1, 0\n\t"
                   "vfcvtl.d.s $vr2, $vr0\n\t"
                   "vst $vr2, %0, 0"
                   : : "r"(&r), "r"(&vs) : "memory", "$f0", "$f2");
  __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(fcsr));
  uint64_t q[2];
  memcpy(q, &r, 16);
  printf("vfcvtl.d.s NaN: %016llx %016llx fcsr=%08x\n", (unsigned long long)q[0],
         (unsigned long long)q[1], fcsr);
  return 0;
}
