// ARM64 guest probe: does each optional feature that Berberis advertises in
// /proc/cpuinfo execute, and correctly, in the interpreter (first call) and
// after JIT translation (later calls)? Prints one line per feature/test.
// Build: clang --target=aarch64-linux-android29 -O1
//        -march=armv8.2-a+fp16+dotprod+rcpc+rdm feature_probe.c
#include <setjmp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/auxv.h>

static sigjmp_buf g_jump;
static volatile int g_signal;
static void on_signal(int sig) {
  g_signal = sig;
  siglongjmp(g_jump, 1);
}

// ---- reference helpers ----
// Exact double -> binary16, round to nearest even (no FZ16, no DN).
static uint16_t half_rne(double x) {
  uint64_t bits;
  memcpy(&bits, &x, 8);
  uint16_t sign = (bits >> 48) & 0x8000;
  int exp = (int)((bits >> 52) & 0x7ff);
  uint64_t frac = bits & 0xfffffffffffffULL;
  if (exp == 0x7ff) return sign | 0x7c00 | (frac ? 0x200 | (uint16_t)(frac >> 42) : 0);
  if (exp == 0 && frac == 0) return sign;
  // value = 1.frac * 2^(exp-1023) (inputs here are never double-subnormal)
  int e = exp - 1023;
  uint64_t m = frac | (1ULL << 52);  // 53-bit significand
  int shift;                          // bits to drop from m
  int he;                             // half biased exponent
  if (e >= -14) {
    he = e + 15;
    shift = 52 - 10;
  } else {
    he = 0;
    shift = 52 - 10 + (-14 - e);
    if (shift > 63) return sign;
  }
  uint64_t kept = m >> shift;
  uint64_t rem = m & ((1ULL << shift) - 1);
  uint64_t halfway = 1ULL << (shift - 1);
  if (rem > halfway || (rem == halfway && (kept & 1))) kept++;
  if (he == 0) return sign | (uint16_t)kept;  // may carry into the normal range
  if (kept >= (1ULL << 11)) {
    kept >>= 1;
    he++;
  }
  if (he >= 31) return sign | 0x7c00;
  return sign | (uint16_t)(he << 10) | (uint16_t)(kept & 0x3ff);
}
static double half_to_double(uint16_t h) {
  int sign = h >> 15, exp = (h >> 10) & 0x1f, frac = h & 0x3ff;
  double v;
  if (exp == 0)
    v = frac * 0x1p-24;
  else if (exp == 31)
    v = frac ? __builtin_nan("") : __builtin_inf();
  else
    v = (1024 + frac) * __builtin_ldexp(1.0, exp - 25);
  return sign ? -v : v;
}

static int g_fail;
static void report(const char* feature, const char* test, int pass, const char* tier) {
  printf("%-7s %-26s %-11s %s\n", feature, test, tier, pass ? "ok" : "WRONG");
  if (!pass) g_fail = 1;
}

// Runs `fn` once (interpreter tier) and then 20 more times (JIT tier).
typedef int (*Check)(void);
static void run(const char* feature, const char* test, Check fn) {
  struct sigaction sa;
  memset(&sa, 0, sizeof(sa));
  sa.sa_handler = on_signal;
  sigaction(SIGILL, &sa, NULL);
  sigaction(SIGSEGV, &sa, NULL);
  sigaction(SIGBUS, &sa, NULL);
  g_signal = 0;
  if (sigsetjmp(g_jump, 1)) {
    printf("%-7s %-26s %-11s SIGNAL %d\n", feature, test, "-", g_signal);
    g_fail = 1;
    return;
  }
  report(feature, test, fn(), "first-call");
  int all = 1;
  for (int i = 0; i < 20; ++i) all &= fn();
  report(feature, test, all, "hot");
}

// ---- FP16 (fphp / asimdhp) ----
static const uint16_t kHalfA[] = {0x3c00, 0x3555, 0x7bff, 0x0001, 0x03ff, 0xc500, 0x3e00, 0x1400};
static const uint16_t kHalfB[] = {0x3c01, 0x1001, 0x7bff, 0x0001, 0x0001, 0x4900, 0x2e66, 0x93ff};

__attribute__((noinline)) static int fp16_scalar_add(void) {
  for (int i = 0; i < 8; ++i) {
    uint16_t r;
    __asm__ volatile("fmov h1, %w1\n fmov h2, %w2\n fadd h0, h1, h2\n fmov %w0, h0"
                     : "=r"(r) : "r"(kHalfA[i]), "r"(kHalfB[i]) : "v0", "v1", "v2");
    if (r != half_rne(half_to_double(kHalfA[i]) + half_to_double(kHalfB[i]))) return 0;
  }
  return 1;
}
__attribute__((noinline)) static int fp16_vector_mul(void) {
  uint16_t out[8];
  __asm__ volatile("ld1 {v1.8h}, [%1]\n ld1 {v2.8h}, [%2]\n fmul v0.8h, v1.8h, v2.8h\n st1 {v0.8h}, [%0]"
                   : : "r"(out), "r"(kHalfA), "r"(kHalfB) : "v0", "v1", "v2", "memory");
  for (int i = 0; i < 8; ++i)
    if (out[i] != half_rne(half_to_double(kHalfA[i]) * half_to_double(kHalfB[i]))) return 0;
  return 1;
}
__attribute__((noinline)) static int fp16_convert(void) {
  static const float kIn[] = {1.0f, 0x1.002p0f, 0x1.003p0f, 65520.0f, 0x1p-25f, 0x1.8p-25f, 3.14159f, -2.0e-5f};
  for (int i = 0; i < 8; ++i) {
    uint16_t r;
    __asm__ volatile("fmov s1, %w1\n fcvt h0, s1\n fmov %w0, h0" : "=r"(r) : "r"(*(const uint32_t*)&kIn[i])
                     : "v0", "v1");
    if (r != half_rne(kIn[i])) return 0;
  }
  return 1;
}

// ---- RDM (asimdrdm) ----
__attribute__((noinline)) static int rdm_sqrdmlah(void) {
  static const int32_t a[4] = {0x40000000, -0x40000000, 0x7fffffff, 12345};
  static const int32_t b[4] = {0x40000000, 0x40000000, 0x7fffffff, -67890};
  static const int32_t acc[4] = {5, 0x7ffffff0, 0x7fffffff, -3};
  int32_t out[4];
  __asm__ volatile("ld1 {v0.4s}, [%1]\n ld1 {v1.4s}, [%2]\n ld1 {v2.4s}, [%3]\n"
                   "sqrdmlah v0.4s, v1.4s, v2.4s\n st1 {v0.4s}, [%0]"
                   : : "r"(out), "r"(acc), "r"(a), "r"(b) : "v0", "v1", "v2", "memory");
  for (int i = 0; i < 4; ++i) {
    __int128 v = ((__int128)acc[i] << 32) + 2 * (__int128)a[i] * b[i] + ((__int128)1 << 31);
    v >>= 32;
    int32_t ref = v > 0x7fffffff ? 0x7fffffff : v < -0x7fffffff - 1 ? -0x7fffffff - 1 : (int32_t)v;
    if (out[i] != ref) return 0;
  }
  return 1;
}

// ---- LRCPC (lrcpc) ----
__attribute__((noinline)) static int lrcpc_ldapr(void) {
  static volatile uint64_t word = 0x1122334455667788ULL;
  uint64_t x;
  uint32_t w, b, h;
  __asm__ volatile("ldapr %0, [%4]\n ldapr %w1, [%4]\n ldaprb %w2, [%4]\n ldaprh %w3, [%4]"
                   : "=&r"(x), "=&r"(w), "=&r"(b), "=&r"(h) : "r"(&word) : "memory");
  return x == 0x1122334455667788ULL && w == 0x55667788u && b == 0x88u && h == 0x7788u;
}

// ---- DCPOP (dcpop) ----
__attribute__((noinline)) static int dcpop_cvap(void) {
  static uint64_t line[8];
  line[0] = 42;
  __asm__ volatile("dc cvap, %0" : : "r"(line) : "memory");
  return line[0] == 42;
}

// ---- CPUID (cpuid): EL0 MRS of ID registers, emulated by the kernel ----
__attribute__((noinline)) static int cpuid_midr(void) {
  uint64_t midr, isar0;
  __asm__ volatile("mrs %0, midr_el1\n mrs %1, id_aa64isar0_el1" : "=r"(midr), "=r"(isar0));
  return ((midr >> 24) & 0xff) == 0x41;  // implementer ARM, like /proc/cpuinfo
}

// ---- dotprod (asimddp) ----
__attribute__((noinline)) static int dot_sdot_udot(void) {
  int8_t a[16], b[16];
  for (int i = 0; i < 16; ++i) {
    a[i] = (int8_t)(i * 37 - 128);
    b[i] = (int8_t)(127 - i * 29);
  }
  int32_t s[4] = {1, -2, 3, 0x7fffff00}, sl[4] = {0, 0, 0, 0};
  uint32_t u[4] = {7, 0, 0xfffff000u, 9};
  __asm__ volatile("ld1 {v0.4s}, [%0]\n ld1 {v1.16b}, [%3]\n ld1 {v2.16b}, [%4]\n"
                   "sdot v0.4s, v1.16b, v2.16b\n st1 {v0.4s}, [%0]\n"
                   "ld1 {v3.4s}, [%1]\n udot v3.4s, v1.16b, v2.16b\n st1 {v3.4s}, [%1]\n"
                   "ld1 {v4.4s}, [%2]\n sdot v4.4s, v1.16b, v2.4b[2]\n st1 {v4.4s}, [%2]"
                   : : "r"(s), "r"(u), "r"(sl), "r"(a), "r"(b) : "v0", "v1", "v2", "v3", "v4", "memory");
  static const int32_t s0[4] = {1, -2, 3, 0x7fffff00};
  static const uint32_t u0[4] = {7, 0, 0xfffff000u, 9};
  for (int i = 0; i < 4; ++i) {
    int32_t rs = s0[i], rl = 0;
    uint32_t ru = u0[i];
    for (int k = 0; k < 4; ++k) {
      rs += a[4 * i + k] * b[4 * i + k];
      ru += (uint8_t)a[4 * i + k] * (uint8_t)b[4 * i + k];
      rl += a[4 * i + k] * b[8 + k];
    }
    if (s[i] != rs || u[i] != ru || sl[i] != rl) return 0;
  }
  return 1;
}

int main(void) {
  unsigned long hwcap = getauxval(AT_HWCAP);
  printf("AT_HWCAP 0x%lx (fphp %lu asimdhp %lu cpuid %lu asimdrdm %lu lrcpc %lu dcpop %lu asimddp %lu)\n",
         hwcap, hwcap >> 9 & 1, hwcap >> 10 & 1, hwcap >> 11 & 1, hwcap >> 12 & 1, hwcap >> 15 & 1,
         hwcap >> 16 & 1, hwcap >> 20 & 1);
  run("fphp", "fadd h (scalar)", fp16_scalar_add);
  run("asimdhp", "fmul .8h (vector)", fp16_vector_mul);
  run("fphp", "fcvt h, s", fp16_convert);
  run("rdm", "sqrdmlah .4s", rdm_sqrdmlah);
  run("lrcpc", "ldapr/ldaprb/ldaprh", lrcpc_ldapr);
  run("dcpop", "dc cvap", dcpop_cvap);
  run("cpuid", "mrs midr_el1/isar0", cpuid_midr);
  run("dotprod", "sdot/udot/sdot[idx]", dot_sdot_udot);
  printf(g_fail ? "SOME FAILED\n" : "ALL OK\n");
  return 0;
}
