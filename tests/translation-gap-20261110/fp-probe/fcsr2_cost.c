// Cost of writing only the FCSR status alias ($fcsr2: Cause+Flags) versus the
// full $fcsr0, and of reading Flags once after a chain of FP ops.
#include <stdint.h>
#include <stdio.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e9 + t.tv_nsec; }
#define N 20000000L
#define T(label, body) do { double t0 = now(); for (long i = 0; i < N; ++i) { body; } printf("%-40s %.2f ns/iter\n", label, (now() - t0) / N); } while (0)
int main(void) {
  float f = 1.0f, g = 1.000001f; uint32_t r;
  T("fadd x4 chain", __asm__ volatile("fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1" : "+f"(f) : "f"(g)));
  T("fadd x4 + movfcsr2gr each", __asm__ volatile("fadd.s %0,%0,%2\n movfcsr2gr %1,$fcsr0\n fadd.s %0,%0,%2\n movfcsr2gr %1,$fcsr0\n fadd.s %0,%0,%2\n movfcsr2gr %1,$fcsr0\n fadd.s %0,%0,%2\n movfcsr2gr %1,$fcsr0" : "+f"(f), "=&r"(r) : "f"(g)));
  T("fadd x4 + one movfcsr2gr", __asm__ volatile("fadd.s %0,%0,%2\n fadd.s %0,%0,%2\n fadd.s %0,%0,%2\n fadd.s %0,%0,%2\n movfcsr2gr %1,$fcsr0" : "+f"(f), "=&r"(r) : "f"(g)));
  T("fadd x4 + movgr2fcsr fcsr2 (clear flags)", __asm__ volatile("movgr2fcsr $fcsr2,$zero\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1" : "+f"(f) : "f"(g)));
  T("fadd x4 + movgr2fcsr fcsr0", __asm__ volatile("movgr2fcsr $fcsr0,$zero\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1\n fadd.s %0,%0,%1" : "+f"(f) : "f"(g)));
  T("independent: 4 fadd, 4 regs, each read", __asm__ volatile("fadd.s $fa4,%2,%2\n movfcsr2gr %1,$fcsr0\n fadd.s $fa5,%2,%2\n movfcsr2gr %1,$fcsr0\n fadd.s $fa6,%2,%2\n movfcsr2gr %1,$fcsr0\n fadd.s $fa7,%2,%2\n movfcsr2gr %1,$fcsr0" : "+f"(f), "=&r"(r) : "f"(g) : "$fa4","$fa5","$fa6","$fa7"));
  T("independent: 4 fadd, 4 regs, no read", __asm__ volatile("fadd.s $fa4,%1,%1\n fadd.s $fa5,%1,%1\n fadd.s $fa6,%1,%1\n fadd.s $fa7,%1,%1" : "+f"(f) : "f"(g) : "$fa4","$fa5","$fa6","$fa7"));
  printf("sink %f %u\n", f, r);
  return 0;
}
