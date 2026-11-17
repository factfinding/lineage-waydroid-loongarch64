// Randomized check of every RDM and dot-product form and of LDAPR widths:
// each form runs 3000 times on random inputs (the first runs interpreted,
// later ones translated) against a C reference.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {
  uint64_t lo, hi;
} V;
static uint64_t g_rng = 0x9E3779B97F4A7C15ULL;
static uint64_t next(void) {
  g_rng ^= g_rng << 13;
  g_rng ^= g_rng >> 7;
  g_rng ^= g_rng << 17;
  return g_rng;
}
static V rnd(void) {
  V v = {next(), next()};
  // Bias some lanes towards saturation edges.
  if ((next() & 7) == 0) v.lo = 0x8000800080008000ULL;
  if ((next() & 7) == 0) v.hi = 0x7fff7fff7fff7fffULL;
  return v;
}
static int64_t lane(V v, int esize, int i) {
  uint8_t b[16];
  memcpy(b, &v, 16);
  if (esize == 16) {
    int16_t x;
    memcpy(&x, b + 2 * i, 2);
    return x;
  }
  int32_t x;
  memcpy(&x, b + 4 * i, 4);
  return x;
}
static int64_t rdm(int64_t acc, int64_t a, int64_t b, int esize, int sub) {
  __int128 v = ((__int128)acc << esize) + (sub ? -2 : 2) * (__int128)a * b + ((__int128)1 << (esize - 1));
  v >>= esize;
  int64_t max = (1LL << (esize - 1)) - 1, min = -(1LL << (esize - 1));
  return v > max ? max : v < min ? min : (int64_t)v;
}

static int g_fail;
static int check_rdm(const char* name, V out, V acc, V a, V b, int esize, int lanes, int sub, int index,
                     int scalar) {
  uint8_t ob[16];
  memcpy(ob, &out, 16);
  for (int i = 0; i < 16 / (esize / 8); ++i) {
    int64_t got = lane(out, esize, i), want;
    if (i >= lanes)
      want = 0;  // 64-bit vectors and scalars zero the rest
    else
      want = rdm(lane(acc, esize, i), lane(a, esize, i), lane(b, esize, index >= 0 ? index : i), esize, sub);
    if (got != want) {
      printf("  %s lane %d: got %lld want %lld acc %lld a %lld b %lld\n", name, i, (long long)got,
             (long long)want, (long long)lane(acc, esize, i), (long long)lane(a, esize, i),
             (long long)lane(b, esize, index >= 0 ? index : i));
      return 0;
    }
  }
  (void)scalar;
  return 1;
}

#define RDM_FORM(fn, asm_op, esize, lanes, sub, index, scalar)                                      \
  static int fn(void) {                                                                             \
    V acc = rnd(), a = rnd(), b = rnd(), out;                                                       \
    __asm__ volatile("ldr q0, [%1]\n ldr q1, [%2]\n ldr q2, [%3]\n" asm_op "\n str q0, [%0]"        \
                     : : "r"(&out), "r"(&acc), "r"(&a), "r"(&b) : "v0", "v1", "v2", "memory");      \
    return check_rdm(#fn, out, acc, a, b, esize, lanes, sub, index, scalar);                        \
  }
RDM_FORM(sqrdmlah_8h, "sqrdmlah v0.8h, v1.8h, v2.8h", 16, 8, 0, -1, 0)
RDM_FORM(sqrdmlah_4h, "sqrdmlah v0.4h, v1.4h, v2.4h", 16, 4, 0, -1, 0)
RDM_FORM(sqrdmlah_4s, "sqrdmlah v0.4s, v1.4s, v2.4s", 32, 4, 0, -1, 0)
RDM_FORM(sqrdmlah_2s, "sqrdmlah v0.2s, v1.2s, v2.2s", 32, 2, 0, -1, 0)
RDM_FORM(sqrdmlsh_8h, "sqrdmlsh v0.8h, v1.8h, v2.8h", 16, 8, 1, -1, 0)
RDM_FORM(sqrdmlsh_4s, "sqrdmlsh v0.4s, v1.4s, v2.4s", 32, 4, 1, -1, 0)
RDM_FORM(sqrdmlah_8h_idx, "sqrdmlah v0.8h, v1.8h, v2.h[5]", 16, 8, 0, 5, 0)
RDM_FORM(sqrdmlah_4s_idx, "sqrdmlah v0.4s, v1.4s, v2.s[3]", 32, 4, 0, 3, 0)
RDM_FORM(sqrdmlsh_4h_idx, "sqrdmlsh v0.4h, v1.4h, v2.h[7]", 16, 4, 1, 7, 0)
RDM_FORM(sqrdmlsh_2s_idx, "sqrdmlsh v0.2s, v1.2s, v2.s[1]", 32, 2, 1, 1, 0)
RDM_FORM(sqrdmlah_h, "sqrdmlah h0, h1, h2", 16, 1, 0, -1, 1)
RDM_FORM(sqrdmlah_s, "sqrdmlah s0, s1, s2", 32, 1, 0, -1, 1)
RDM_FORM(sqrdmlsh_s, "sqrdmlsh s0, s1, s2", 32, 1, 1, -1, 1)
RDM_FORM(sqrdmlah_s_idx, "sqrdmlah s0, s1, v2.s[2]", 32, 1, 0, 2, 1)
RDM_FORM(sqrdmlsh_h_idx, "sqrdmlsh h0, h1, v2.h[6]", 16, 1, 1, 6, 1)

static int check_dot(const char* name, V out, V acc, V a, V b, int is_signed, int lanes, int index) {
  int8_t sa[16], sb[16];
  memcpy(sa, &a, 16);
  memcpy(sb, &b, 16);
  for (int i = 0; i < 4; ++i) {
    uint32_t want = 0;
    if (i < lanes) {
      int bi = index >= 0 ? index : i;
      int64_t sum = (int32_t)lane(acc, 32, i);
      for (int k = 0; k < 4; ++k)
        sum += is_signed ? (int64_t)sa[4 * i + k] * sb[4 * bi + k]
                         : (int64_t)(uint8_t)sa[4 * i + k] * (uint8_t)sb[4 * bi + k];
      want = (uint32_t)sum;
    }
    uint32_t got = (uint32_t)lane(out, 32, i);
    if (got != want) {
      printf("  %s lane %d: got 0x%x want 0x%x\n", name, i, got, want);
      return 0;
    }
  }
  return 1;
}
#define DOT_FORM(fn, asm_op, is_signed, lanes, index)                                               \
  static int fn(void) {                                                                             \
    V acc = rnd(), a = rnd(), b = rnd(), out;                                                       \
    __asm__ volatile("ldr q0, [%1]\n ldr q1, [%2]\n ldr q2, [%3]\n" asm_op "\n str q0, [%0]"        \
                     : : "r"(&out), "r"(&acc), "r"(&a), "r"(&b) : "v0", "v1", "v2", "memory");      \
    return check_dot(#fn, out, acc, a, b, is_signed, lanes, index);                                 \
  }
DOT_FORM(sdot_4s, "sdot v0.4s, v1.16b, v2.16b", 1, 4, -1)
DOT_FORM(udot_4s, "udot v0.4s, v1.16b, v2.16b", 0, 4, -1)
DOT_FORM(sdot_2s, "sdot v0.2s, v1.8b, v2.8b", 1, 2, -1)
DOT_FORM(udot_2s, "udot v0.2s, v1.8b, v2.8b", 0, 2, -1)
DOT_FORM(sdot_4s_idx, "sdot v0.4s, v1.16b, v2.4b[3]", 1, 4, 3)
DOT_FORM(udot_4s_idx, "udot v0.4s, v1.16b, v2.4b[1]", 0, 4, 1)
DOT_FORM(sdot_2s_idx, "sdot v0.2s, v1.8b, v2.4b[2]", 1, 2, 2)
DOT_FORM(udot_2s_idx, "udot v0.2s, v1.8b, v2.4b[0]", 0, 2, 0)

static int ldapr_forms(void) {
  static volatile uint64_t word;
  word = next();
  uint64_t x, w, h, b;
  __asm__ volatile("ldapr %0, [%4]\n ldapr %w1, [%4]\n ldaprh %w2, [%4]\n ldaprb %w3, [%4]"
                   : "=&r"(x), "=&r"(w), "=&r"(h), "=&r"(b) : "r"(&word) : "memory");
  uint64_t v = word;
  return x == v && w == (uint32_t)v && h == (uint16_t)v && b == (uint8_t)v;
}

static void run(const char* name, int (*fn)(void)) {
  int first = fn(), hot = 1;
  for (int i = 0; i < 3000; ++i) hot &= fn();
  printf("%-18s first-call %-5s hot %s\n", name, first ? "ok" : "WRONG", hot ? "ok" : "WRONG");
  if (!first || !hot) g_fail = 1;
}
#define RUN(fn) run(#fn, fn)

int main(void) {
  RUN(sqrdmlah_8h); RUN(sqrdmlah_4h); RUN(sqrdmlah_4s); RUN(sqrdmlah_2s);
  RUN(sqrdmlsh_8h); RUN(sqrdmlsh_4s);
  RUN(sqrdmlah_8h_idx); RUN(sqrdmlah_4s_idx); RUN(sqrdmlsh_4h_idx); RUN(sqrdmlsh_2s_idx);
  RUN(sqrdmlah_h); RUN(sqrdmlah_s); RUN(sqrdmlsh_s); RUN(sqrdmlah_s_idx); RUN(sqrdmlsh_h_idx);
  RUN(sdot_4s); RUN(udot_4s); RUN(sdot_2s); RUN(udot_2s);
  RUN(sdot_4s_idx); RUN(udot_4s_idx); RUN(sdot_2s_idx); RUN(udot_2s_idx);
  RUN(ldapr_forms);
  printf(g_fail ? "SOME FAILED\n" : "ALL OK\n");
  return 0;
}
