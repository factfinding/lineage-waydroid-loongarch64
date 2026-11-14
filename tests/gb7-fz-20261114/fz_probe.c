// ARM64 guest probe: FP loop throughput with FPCR.FZ clear and set.
// Geekbench 7 sets FZ (orr #0x1000000; msr fpcr) for some workloads.
#include <stdint.h>
#include <stdio.h>
#include <time.h>

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}
static void set_fz(int on) {
  uint64_t v;
  __asm__ volatile("mrs %0, fpcr" : "=r"(v));
  v = on ? v | (1ull << 24) : v & ~(1ull << 24);
  __asm__ volatile("msr fpcr, %0" ::"r"(v));
}
#define N 4096
static float a[N], b[N], c[N];

__attribute__((noinline)) static float vector_kernel(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; ++i) c[i] = a[i] * b[i] + c[i] * 0.5f;  // vectorized FMLA/FMUL
  return c[reps % N];
}
__attribute__((noinline)) static float scalar_kernel(int reps) {
  float s = 1.0f;
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; ++i) s = s * 0.9999f + a[i];  // loop-carried scalar chain
  return s;
}

int main(void) {
  for (int i = 0; i < N; ++i) {
    a[i] = 1.0f + i * 1e-4f;
    b[i] = 0.5f + i * 1e-5f;
    c[i] = 0.25f;
  }
  for (int fz = 0; fz <= 1; ++fz) {
    set_fz(fz);
    vector_kernel(20);
    scalar_kernel(5);
    double t0 = now();
    float v = vector_kernel(200);
    double t1 = now();
    float s = scalar_kernel(50);
    double t2 = now();
    printf("fz=%d vector %.2f ns/elem scalar %.2f ns/elem (%g %g)\n", fz,
           (t1 - t0) / (200.0 * N), (t2 - t1) / (50.0 * N), v, s);
  }
  return 0;
}
