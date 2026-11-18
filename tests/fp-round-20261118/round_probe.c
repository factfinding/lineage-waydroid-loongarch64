// FRINT, fixed-point conversion and UCVTF-from-X costs, ns per element, with
// a checksum of the result bits. The first FP operations set FPSR.IXC, as
// in ordinary code.
#include <arm_neon.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define N 4096
static float in[N], out[N];
static int32_t iin[N], iout[N];
static uint64_t uin[N];
static double dout[N];

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}

#define VEC_LOOP(name, body)                              \
  __attribute__((noinline)) static void name(int reps) {  \
    for (int r = 0; r < reps; ++r)                        \
      for (int i = 0; i < N; i += 4) body;                \
  }
VEC_LOOP(frintm_4s, vst1q_f32(out + i, vrndmq_f32(vld1q_f32(in + i))))
VEC_LOOP(frintn_4s, vst1q_f32(out + i, vrndnq_f32(vld1q_f32(in + i))))
VEC_LOOP(frintz_4s, vst1q_f32(out + i, vrndq_f32(vld1q_f32(in + i))))
VEC_LOOP(scvtf_fixed_4s, vst1q_f32(out + i, vcvtq_n_f32_s32(vld1q_s32(iin + i), 8)))
VEC_LOOP(fcvtzs_fixed_4s, vst1q_s32(iout + i, vcvtq_n_s32_f32(vld1q_f32(in + i), 8)))

__attribute__((noinline)) static void floor_scalar(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; ++i) out[i] = __builtin_floorf(in[i]);
}
__attribute__((noinline)) static void ucvtf_d_x(int reps) {
  for (int r = 0; r < reps; ++r)
#pragma clang loop vectorize(disable)
    for (int i = 0; i < N; ++i) dout[i] = (double)uin[i];
}
__attribute__((noinline)) static void ucvtf_s_x(int reps) {
  for (int r = 0; r < reps; ++r)
#pragma clang loop vectorize(disable)
    for (int i = 0; i < N; ++i) out[i] = (float)uin[i];
}
static double din[N];
__attribute__((noinline)) static void fcvtn_loop(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) {
      float32x2_t lo = vcvt_f32_f64(vld1q_f64(din + i));
      vst1q_f32(out + i, vcvt_high_f32_f64(lo, vld1q_f64(din + i + 2)));
    }
}
__attribute__((noinline)) static void fcvtl_loop(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; i += 4) {
      float32x4_t x = vld1q_f32(in + i);
      vst1q_f64(dout + i, vcvt_f64_f32(vget_low_f32(x)));
      vst1q_f64(dout + i + 2, vcvt_high_f64_f32(x));
    }
}

static uint32_t checksum(const void* p, size_t bytes) {
  uint32_t sum = 0;
  for (size_t i = 0; i < bytes / 4; ++i) {
    uint32_t w;
    memcpy(&w, (const char*)p + 4 * i, 4);
    sum = sum * 31 + w;
  }
  return sum;
}
static void time_it(const char* name, void (*fn)(int), const void* result, size_t bytes) {
  fn(5);
  double t0 = now();
  fn(200);
  double t1 = now();
  printf("%-20s %6.2f ns/elem  sum=%08x\n", name, (t1 - t0) / (200.0 * N), checksum(result, bytes));
}

int main(void) {
  volatile float seed = 0.37f;
  for (int i = 0; i < N; ++i) {
    in[i] = (i - N / 2) * seed;  // inexact: sets FPSR.IXC
    iin[i] = (i - N / 2) * 977;
    uin[i] = (uint64_t)i * 0x9E3779B97F4A7C15ull;
    din[i] = (i - N / 2) * (double)seed * 1.0000001;
  }
  time_it("frintm 4s", frintm_4s, out, sizeof(out));
  time_it("frintn 4s", frintn_4s, out, sizeof(out));
  time_it("frintz 4s", frintz_4s, out, sizeof(out));
  time_it("floorf scalar", floor_scalar, out, sizeof(out));
  time_it("scvtf #8 4s", scvtf_fixed_4s, out, sizeof(out));
  time_it("fcvtzs #8 4s", fcvtzs_fixed_4s, iout, sizeof(iout));
  time_it("ucvtf d, x", ucvtf_d_x, dout, sizeof(dout));
  time_it("ucvtf s, x", ucvtf_s_x, out, sizeof(out));
  time_it("fcvtn + fcvtn2", fcvtn_loop, out, sizeof(out));
  time_it("fcvtl + fcvtl2", fcvtl_loop, dout, sizeof(dout));
  return 0;
}
