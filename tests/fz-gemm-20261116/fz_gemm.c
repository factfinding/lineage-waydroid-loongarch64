// ARM64 guest probe: an SGEMM micro-kernel shaped like the Geekbench 7
// Video Player hot loop (gb:0x1d600d0): per k step two B quads and four A
// lanes feed eight by-element FMLA .4s. Timed with FPCR.FZ clear and set,
// for several input distributions.
#include <arm_neon.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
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

#define K 256
static float A[K * 4], B[K * 8];
static float C[4 * 8];

// C[4x8] += A[4xK] * B[Kx8]; A stored k-major (4 per k), B k-major (8 per k).
__attribute__((noinline)) static void kernel(int reps) {
  for (int r = 0; r < reps; ++r) {
    float32x4_t c00 = vdupq_n_f32(0), c01 = vdupq_n_f32(0), c10 = vdupq_n_f32(0),
                c11 = vdupq_n_f32(0), c20 = vdupq_n_f32(0), c21 = vdupq_n_f32(0),
                c30 = vdupq_n_f32(0), c31 = vdupq_n_f32(0);
    const float* a = A;
    const float* b = B;
    for (int k = 0; k < K; ++k, a += 4, b += 8) {
      float32x4_t b0 = vld1q_f32(b), b1 = vld1q_f32(b + 4), av = vld1q_f32(a);
      c00 = vfmaq_laneq_f32(c00, b0, av, 0);
      c01 = vfmaq_laneq_f32(c01, b1, av, 0);
      c10 = vfmaq_laneq_f32(c10, b0, av, 1);
      c11 = vfmaq_laneq_f32(c11, b1, av, 1);
      c20 = vfmaq_laneq_f32(c20, b0, av, 2);
      c21 = vfmaq_laneq_f32(c21, b1, av, 2);
      c30 = vfmaq_laneq_f32(c30, b0, av, 3);
      c31 = vfmaq_laneq_f32(c31, b1, av, 3);
    }
    vst1q_f32(C + 0, vaddq_f32(vld1q_f32(C + 0), c00));
    vst1q_f32(C + 4, vaddq_f32(vld1q_f32(C + 4), c01));
    vst1q_f32(C + 8, vaddq_f32(vld1q_f32(C + 8), c10));
    vst1q_f32(C + 12, vaddq_f32(vld1q_f32(C + 12), c11));
    vst1q_f32(C + 16, vaddq_f32(vld1q_f32(C + 16), c20));
    vst1q_f32(C + 20, vaddq_f32(vld1q_f32(C + 20), c21));
    vst1q_f32(C + 24, vaddq_f32(vld1q_f32(C + 24), c30));
    vst1q_f32(C + 28, vaddq_f32(vld1q_f32(C + 28), c31));
  }
}

static float uniform(void) { return (float)rand() / RAND_MAX * 2.0f - 1.0f; }

static void fill(int mode) {
  srand(1);
  for (int i = 0; i < K * 4; ++i) A[i] = uniform();
  for (int i = 0; i < K * 8; ++i) {
    float x = uniform();
    switch (mode) {
      case 1:  // ReLU-like: half exact zeros
        if (x < 0) x = 0;
        break;
      case 2:  // 1% tiny normals
        if (rand() % 100 == 0) x = 1e-20f;
        break;
      case 3:  // 1% subnormals
        if (rand() % 100 == 0) x = 1e-40f;
        break;
    }
    B[i] = x;
  }
  memset(C, 0, sizeof(C));
}

int main(int argc, char** argv) {
  const int reps = argc > 1 ? atoi(argv[1]) : 2000;
  const char* names[] = {"uniform", "half-zero", "tiny-1%", "subnormal-1%"};
  for (int mode = 0; mode < 4; ++mode) {
    fill(mode);
    for (int fz = 0; fz <= 1; ++fz) {
      set_fz(fz);
      kernel(reps / 10);
      double t0 = now();
      kernel(reps);
      double t1 = now();
      set_fz(0);
      printf("%-13s fz=%d %.3f ns/fmla (C0=%g)\n", names[mode], fz,
             (t1 - t0) / (reps * (double)K * 8), C[0]);
    }
  }
  return 0;
}
