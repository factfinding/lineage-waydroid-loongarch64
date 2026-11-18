// Scalar UCVTF from X registers (inline assembly, so no vectorizer rewrites
// it), ns per element, with a checksum of the result bits.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define N 4096
static uint64_t uin[N];
static float sout[N];
static double dout[N];

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e9 + t.tv_nsec;
}
__attribute__((noinline)) static void to_single(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; ++i) {
      float f;
      __asm__("ucvtf %s0, %x1" : "=w"(f) : "r"(uin[i]));
      sout[i] = f;
    }
}
__attribute__((noinline)) static void to_double(int reps) {
  for (int r = 0; r < reps; ++r)
    for (int i = 0; i < N; ++i) {
      double d;
      __asm__("ucvtf %d0, %x1" : "=w"(d) : "r"(uin[i]));
      dout[i] = d;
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
  for (int i = 0; i < N; ++i) uin[i] = (uint64_t)i * 0x9E3779B97F4A7C15ull;
  time_it("ucvtf s, x (asm)", to_single, sout, sizeof(sout));
  time_it("ucvtf d, x (asm)", to_double, dout, sizeof(dout));
  return 0;
}
