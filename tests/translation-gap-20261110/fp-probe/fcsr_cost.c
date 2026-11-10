// Cost of FCSR writes on the host core: same value, alternating value, and
// with an FP op in between (dependency on the FP pipeline).
#include <stdint.h>
#include <stdio.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e9 + t.tv_nsec; }
#define N 20000000L
int main(void) {
  double t0, t1; float f = 1.0f, g = 1.000001f;
  t0 = now();
  for (long i = 0; i < N; ++i) __asm__ volatile("addi.d $zero, $zero, 0" ::: "memory");
  t1 = now(); double base = (t1 - t0) / N;
  printf("empty loop                 %.2f ns/iter\n", base);
  t0 = now();
  for (long i = 0; i < N; ++i) __asm__ volatile("movgr2fcsr $fcsr0, $zero" ::: "memory");
  t1 = now(); printf("movgr2fcsr same value      %.2f ns/iter\n", (t1 - t0) / N);
  t0 = now();
  for (long i = 0; i < N; ++i) { uint64_t v = (i & 1) << 8; __asm__ volatile("movgr2fcsr $fcsr0, %0" :: "r"(v) : "memory"); }
  __asm__ volatile("movgr2fcsr $fcsr0, $zero");
  t1 = now(); printf("movgr2fcsr alternating RM  %.2f ns/iter\n", (t1 - t0) / N);
  t0 = now();
  for (long i = 0; i < N; ++i) __asm__ volatile("fadd.s %0, %0, %1\n movgr2fcsr $fcsr0, $zero" : "+f"(f) : "f"(g) : "memory");
  t1 = now(); printf("fadd.s + movgr2fcsr        %.2f ns/iter\n", (t1 - t0) / N);
  t0 = now();
  for (long i = 0; i < N; ++i) __asm__ volatile("fadd.s %0, %0, %1" : "+f"(f) : "f"(g) : "memory");
  t1 = now(); printf("fadd.s alone (dep chain)   %.2f ns/iter\n", (t1 - t0) / N);
  uint32_t r;
  t0 = now();
  for (long i = 0; i < N; ++i) __asm__ volatile("fadd.s %0, %0, %2\n movfcsr2gr %1, $fcsr0" : "+f"(f), "=r"(r) : "f"(g) : "memory");
  t1 = now(); printf("fadd.s + movfcsr2gr        %.2f ns/iter\n", (t1 - t0) / N);
  printf("sink %f\n", f);
  return 0;
}
