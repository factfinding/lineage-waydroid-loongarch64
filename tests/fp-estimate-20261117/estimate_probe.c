// FRECPE/FRSQRTE cost as used in practice: reciprocal and reciprocal square
// root estimates refined by two Newton steps (FRECPS/FRSQRTS), next to plain
// division and square root, ns per element. Also prints the largest error of
// each result against the exact value, in units in the last place (float),
// and a checksum of the result bits.
#include <arm_neon.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define N 4096
static float in[N], out[N];

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}

__attribute__((noinline)) static void rsqrt_newton(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) {
      float32x4_t x = vld1q_f32(in + i);
      float32x4_t y = vrsqrteq_f32(x);
      y = vmulq_f32(y, vrsqrtsq_f32(vmulq_f32(x, y), y));
      y = vmulq_f32(y, vrsqrtsq_f32(vmulq_f32(x, y), y));
      vst1q_f32(out + i, y);
    }
}
__attribute__((noinline)) static void recip_newton(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) {
      float32x4_t x = vld1q_f32(in + i);
      float32x4_t y = vrecpeq_f32(x);
      y = vmulq_f32(y, vrecpsq_f32(x, y));
      y = vmulq_f32(y, vrecpsq_f32(x, y));
      vst1q_f32(out + i, y);
    }
}
__attribute__((noinline)) static void rsqrt_estimate_only(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) vst1q_f32(out + i, vrsqrteq_f32(vld1q_f32(in + i)));
}
__attribute__((noinline)) static void recip_estimate_only(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) vst1q_f32(out + i, vrecpeq_f32(vld1q_f32(in + i)));
}
__attribute__((noinline)) static void div_sqrt(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) {
      float32x4_t x = vld1q_f32(in + i);
      vst1q_f32(out + i, vdivq_f32(vdupq_n_f32(1.0f), vsqrtq_f32(x)));
    }
}

static double ref_rsqrt(double x) { return 1.0 / sqrt(x); }
static double ref_recip(double x) { return 1.0 / x; }

static void time_it(const char* name, void (*fn)(int), double (*ref)(double)) {
  fn(5);
  double t0 = now();
  fn(200);
  double t1 = now();
  double max_ulp = 0;
  uint32_t sum = 0;
  for (int i = 0; i < N; ++i) {
    const double exact = ref(in[i]);
    const double ulp = ldexp(1.0, ilogb(exact) - 23);
    const double e = fabs(out[i] - exact) / ulp;
    if (e > max_ulp) max_ulp = e;
    uint32_t bits;
    memcpy(&bits, &out[i], 4);
    sum = sum * 31 + bits;
  }
  printf("%-22s %6.2f ns/elem  max_err=%8.2f ulp  sum=%08x\n", name, (t1 - t0) / (200.0 * N),
         max_ulp, sum);
}

int main(void) {
  for (int i = 0; i < N; ++i) in[i] = 0.5f + i * 0.37f;
  time_it("rsqrte + 2 frsqrts", rsqrt_newton, ref_rsqrt);
  time_it("recpe + 2 frecps", recip_newton, ref_recip);
  time_it("rsqrte only", rsqrt_estimate_only, ref_rsqrt);
  time_it("recpe only", recip_estimate_only, ref_recip);
  time_it("1/sqrt (div, sqrt)", div_sqrt, ref_rsqrt);
  return 0;
}
