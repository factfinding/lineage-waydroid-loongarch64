// Per-call cost of call boundaries under translation.
// Each case runs N iterations and prints ns/iteration. A volatile sink keeps
// every call live. Build identically for aarch64 (translated) and loongarch64.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static volatile uint64_t sink;
static char src[64] = "0123456789abcdef0123456789abcdef";
static char dst[64];

static double now(void) {
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec * 1e9 + ts.tv_nsec;
}

__attribute__((noinline)) static uint64_t leaf_add(uint64_t x) { return x * 3 + 1; }
__attribute__((noinline)) static float leaf_fmax(float a, float b) { return fmaxf(a, b); }
__attribute__((noinline)) static uint64_t mid(uint64_t x) { return leaf_add(x) ^ leaf_add(x + 1); }

#define CASE(name, body)                                   \
  do {                                                     \
    for (long i = 0; i < n / 10; ++i) { body; }            \
    double t0 = now();                                     \
    for (long i = 0; i < n; ++i) { body; }                 \
    double t1 = now();                                     \
    printf("CASE %-16s %10.2f ns/iter\n", name, (t1 - t0) / n); \
  } while (0)

int main(int argc, char** argv) {
  long n = argc > 1 ? atol(argv[1]) : 2000000;
  uint64_t acc = 0;
  float f = 1.0f;
  double d = 0.5;
  CASE("empty_loop", acc += i);
  CASE("guest_leaf_call", acc += leaf_add(i));
  CASE("guest_nested_call", acc += mid(i));
  CASE("guest_fmax_call", f = leaf_fmax(f, (float)(i & 7)); acc += (uint64_t)f);
  CASE("host_memcpy16", memcpy(dst, src + (i & 7), 16); acc += dst[3]);
  CASE("host_strlen16", src[16] = 0; acc += strlen(src + (i & 7)));
  CASE("host_cos", d = cos(d + 1e-9); acc += (uint64_t)(d * 1000));
  CASE("host_clock_gettime", struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); acc += ts.tv_nsec);
  sink = acc;
  printf("CHECK %llu\n", (unsigned long long)(acc & 0xffff));
  return 0;
}
