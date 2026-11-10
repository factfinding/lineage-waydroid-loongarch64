// Differential test: ARM64 FP semantics (reference, run under qemu-aarch64)
// versus the proposed native LoongArch64 lowerings (run natively on LA64).
//
// Both builds are freestanding (raw Linux syscalls, generic syscall numbers).
//   aarch64:      ./fp_diff-aarch64 SEED COUNT > ref.bin
//   loongarch64:  ./fp_diff-loongarch64 SEED COUNT ref.bin
// The LA build regenerates identical inputs, evaluates its lowering, and
// reports mismatches classified by operand class. Default FPCR/FCSR only
// (round-to-nearest, no FZ/DN/AH, traps disabled).
#include <stdint.h>

typedef uint64_t u64;
typedef uint32_t u32;

// ---------------------------------------------------------------- syscalls
static long sys3(long n, long a, long b, long c) {
#if defined(__aarch64__)
  register long x8 __asm__("x8") = n, x0 __asm__("x0") = a, x1 __asm__("x1") = b,
                x2 __asm__("x2") = c;
  __asm__ volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2) : "memory");
  return x0;
#else
  register long a7 __asm__("$a7") = n, a0 __asm__("$a0") = a, a1 __asm__("$a1") = b,
                a2 __asm__("$a2") = c;
  __asm__ volatile("syscall 0" : "+r"(a0) : "r"(a7), "r"(a1), "r"(a2)
                   : "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7", "$t8", "memory");
  return a0;
#endif
}
static long sys4(long n, long a, long b, long c, long d) {
#if defined(__aarch64__)
  register long x8 __asm__("x8") = n, x0 __asm__("x0") = a, x1 __asm__("x1") = b,
                x2 __asm__("x2") = c, x3 __asm__("x3") = d;
  __asm__ volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3) : "memory");
  return x0;
#else
  register long a7 __asm__("$a7") = n, a0 __asm__("$a0") = a, a1 __asm__("$a1") = b,
                a2 __asm__("$a2") = c, a3 __asm__("$a3") = d;
  __asm__ volatile("syscall 0" : "+r"(a0) : "r"(a7), "r"(a1), "r"(a2), "r"(a3)
                   : "$t0", "$t1", "$t2", "$t3", "$t4", "$t5", "$t6", "$t7", "$t8", "memory");
  return a0;
#endif
}
enum { kOpenat = 56, kClose = 57, kRead = 63, kWrite = 64, kExit = 93 };
static void write_all(int fd, const void* p, long n) {
  const char* c = (const char*)p;
  while (n > 0) {
    long w = sys3(kWrite, fd, (long)c, n);
    if (w <= 0) sys3(kExit, 3, 0, 0);
    c += w;
    n -= w;
  }
}
static void read_all(int fd, void* p, long n) {
  char* c = (char*)p;
  while (n > 0) {
    long r = sys3(kRead, fd, (long)c, n);
    if (r <= 0) sys3(kExit, 4, 0, 0);
    c += r;
    n -= r;
  }
}
static long slen(const char* s) { long n = 0; while (s[n]) ++n; return n; }
static void puts_(const char* s) { write_all(2, s, slen(s)); }
static void putu(u64 v, int base, int width) {
  char b[32]; int i = 31; b[i] = 0;
  do { int d = v % base; b[--i] = d < 10 ? '0' + d : 'a' + d - 10; v /= base; --width; } while (v || width > 0);
  puts_(b + i);
}
static u64 atou(const char* s) { u64 v = 0; while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0'); return v; }

// Freestanding builds still may emit these.
void* memcpy(void* d, const void* s, unsigned long n) {
  char* dc = (char*)d; const char* sc = (const char*)s;
  while (n--) *dc++ = *sc++;
  return d;
}
void* memset(void* d, int c, unsigned long n) {
  char* dc = (char*)d;
  while (n--) *dc++ = (char)c;
  return d;
}

// ---------------------------------------------------------------- inputs
static u64 rng_state;
static u64 rnd(void) {
  u64 x = rng_state;
  x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
  rng_state = x;
  return x * 0x2545F4914F6CDD1DULL;
}
static const u32 kSpecialS[] = {
    0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007fffff, 0x807fffff, 0x00800000,
    0x80800000, 0x00800001, 0x7f7fffff, 0xff7fffff, 0x7f800000, 0xff800000, 0x7fc00000,
    0xffc00000, 0x7fc00001, 0x7fffffff, 0x7f800001, 0xff800001, 0x7fbfffff, 0x3f800000,
    0xbf800000, 0x3f000000, 0x4f000000, 0xcf000000, 0x4effffff, 0x5f000000, 0xdf000000,
    0x4f800000, 0x3effffff, 0x00400000, 0x01000000, 0x33800000, 0x34000000};
static const u64 kSpecialD[] = {
    0x0ULL, 0x8000000000000000ULL, 0x1ULL, 0x8000000000000001ULL, 0x000fffffffffffffULL,
    0x0010000000000000ULL, 0x8010000000000000ULL, 0x0010000000000001ULL,
    0x7fefffffffffffffULL, 0xffefffffffffffffULL, 0x7ff0000000000000ULL,
    0xfff0000000000000ULL, 0x7ff8000000000000ULL, 0xfff8000000000000ULL,
    0x7ff8000000000001ULL, 0x7fffffffffffffffULL, 0x7ff0000000000001ULL,
    0x7ff7ffffffffffffULL, 0x3ff0000000000000ULL, 0xbff0000000000000ULL,
    0x41e0000000000000ULL, 0xc1e0000000000000ULL, 0x43e0000000000000ULL,
    0xc3e0000000000000ULL, 0x41dfffffffc00000ULL, 0x41efffffffe00000ULL,
    0x3810000000000000ULL, 0x36a0000000000000ULL, 0x47efffffe0000000ULL,
    0x380fffffe0000000ULL, 0x3fe0000000000000ULL};
static u64 gen(int width) {
  u64 r = rnd();
  unsigned mode = r & 7;
  if (mode < 3) {  // special value
    if (width == 32) return kSpecialS[(r >> 8) % (sizeof kSpecialS / sizeof kSpecialS[0])];
    return kSpecialD[(r >> 8) % (sizeof kSpecialD / sizeof kSpecialD[0])];
  }
  u64 b = rnd();
  if (mode < 5) {  // random significand, exponent near the normal/subnormal or overflow edges
    unsigned edge = (r >> 3) & 3;
    if (width == 32) {
      u32 e = edge == 0 ? (r >> 5) % 4 : edge == 1 ? 252 + (r >> 5) % 4 : 100 + (r >> 5) % 56;
      return ((b >> 40) & 0x80000000u) | (e << 23) | (b & 0x7fffff);
    }
    u64 e = edge == 0 ? (r >> 5) % 4 : edge == 1 ? 2044 + (r >> 5) % 4 : 900 + (r >> 5) % 250;
    return (b & 0x8000000000000000ULL) | (e << 52) | (b & 0xfffffffffffffULL);
  }
  if (mode == 5) {  // NaN with random payload, quiet or signaling
    if (width == 32) return ((b >> 40) & 0x80000000u) | 0x7f800000u | ((b & 0x7fffff) | 1);
    return (b & 0x8000000000000000ULL) | 0x7ff0000000000000ULL | ((b & 0xfffffffffffffULL) | 1);
  }
  return width == 32 ? (b & 0xffffffffu) : b;  // raw bits
}
static unsigned cls(u64 v, int width) {  // 0 zero 1 sub 2 normal 3 inf 4 qnan 5 snan
  u64 exp, frac, qbit;
  if (width == 32) { exp = (v >> 23) & 0xff; frac = v & 0x7fffff; qbit = 1u << 22; if (exp == 0xff) exp = ~0ULL; }
  else { exp = (v >> 52) & 0x7ff; frac = v & 0xfffffffffffffULL; qbit = 1ULL << 51; if (exp == 0x7ff) exp = ~0ULL; }
  if (exp == 0) return frac ? 1 : 0;
  if (exp != ~0ULL) return 2;
  if (!frac) return 3;
  return (frac & qbit) ? 4 : 5;
}

// ---------------------------------------------------------------- ops
// Each op: up to three operands (raw bits), result (raw, 64 or 128 bits),
// flags in ARM FPSR order (IOC bit0 DZC1 OFC2 UFC3 IXC4).
typedef struct { u64 lo, hi; u32 flags; } Result;
enum Kind { kUnary, kBinary, kTernary };
typedef struct { const char* name; int width; int kind; int vector; } Op;
static const Op kOps[] = {
    {"fadd_s", 32, kBinary, 0},   {"fadd_d", 64, kBinary, 0},  {"fsub_s", 32, kBinary, 0},
    {"fsub_d", 64, kBinary, 0},   {"fmul_s", 32, kBinary, 0},  {"fmul_d", 64, kBinary, 0},
    {"fdiv_s", 32, kBinary, 0},   {"fdiv_d", 64, kBinary, 0},  {"fsqrt_s", 32, kUnary, 0},
    {"fsqrt_d", 64, kUnary, 0},   {"fmaxnm_s", 32, kBinary, 0}, {"fmaxnm_d", 64, kBinary, 0},
    {"fminnm_s", 32, kBinary, 0}, {"fminnm_d", 64, kBinary, 0}, {"fmax_s", 32, kBinary, 0},
    {"fmax_d", 64, kBinary, 0},   {"fmin_s", 32, kBinary, 0},  {"fmin_d", 64, kBinary, 0},
    {"fmadd_s", 32, kTernary, 0}, {"fmadd_d", 64, kTernary, 0}, {"fcvtzs_ws", 32, kUnary, 0},
    {"fcvtzs_xd", 64, kUnary, 0}, {"fcvtzs_xs", 32, kUnary, 0}, {"fcvtzs_wd", 64, kUnary, 0},
    {"fcvtzu_ws", 32, kUnary, 0}, {"scvtf_sx", 64, kUnary, 0}, {"scvtf_dx", 64, kUnary, 0},
    {"fcvt_ds", 32, kUnary, 0},   {"fcvt_sd", 64, kUnary, 0},  {"fabs_s", 32, kUnary, 0},
    {"fneg_d", 64, kUnary, 0},    {"fcmp_s", 32, kBinary, 0},  {"fcmp_d", 64, kBinary, 0},
    {"fcmpe_s", 32, kBinary, 0},  {"fadd_4s", 32, kBinary, 1}, {"fmul_4s", 32, kBinary, 1},
    {"fmla_4s", 32, kTernary, 1}, {"fmaxnm_4s", 32, kBinary, 1}, {"fminnm_4s", 32, kBinary, 1},
    {"fadd_2d", 64, kBinary, 1},  {"fmla_2d", 64, kTernary, 1},
};
enum { kNumOps = sizeof kOps / sizeof kOps[0] };
static int streq(const char* a, const char* b) { while (*a && *a == *b) ++a, ++b; return *a == *b; }

#if defined(__aarch64__)
static inline void clear_fpsr(void) { __asm__ volatile("msr fpsr, xzr"); }
static inline u32 read_flags(void) { u64 v; __asm__ volatile("mrs %0, fpsr" : "=r"(v)); return v & 0x1f; }
#define S2(insn) __asm__ volatile("fmov s0, %w1\n fmov s1, %w2\n " insn "\n fmov %w0, s2" : "=r"(r32) : "r"((u32)a), "r"((u32)b) : "v0", "v1", "v2")
#define D2(insn) __asm__ volatile("fmov d0, %1\n fmov d1, %2\n " insn "\n fmov %0, d2" : "=r"(r64) : "r"(a), "r"(b) : "v0", "v1", "v2")
static Result eval(const Op* op, u64 a, u64 b, u64 c, u64 a2, u64 b2, u64 c2) {
  Result res = {0, 0, 0};
  u32 r32 = 0; u64 r64 = 0;
  const char* n = op->name;
  clear_fpsr();
  if (op->vector) {
    // Lanes: op->width 32 -> 4 lanes from (a,a2) etc packed pairwise.
    u64 lo, hi;
    __asm__ volatile("fmov d0, %0\n mov v0.d[1], %1" :: "r"(a), "r"(a2) : "v0");
    __asm__ volatile("fmov d1, %0\n mov v1.d[1], %1" :: "r"(b), "r"(b2) : "v1");
    __asm__ volatile("fmov d2, %0\n mov v2.d[1], %1" :: "r"(c), "r"(c2) : "v2");
    if (streq(n, "fadd_4s")) __asm__ volatile("fadd v2.4s, v0.4s, v1.4s" ::: "v2");
    else if (streq(n, "fmul_4s")) __asm__ volatile("fmul v2.4s, v0.4s, v1.4s" ::: "v2");
    else if (streq(n, "fmla_4s")) __asm__ volatile("fmla v2.4s, v0.4s, v1.4s" ::: "v2");
    else if (streq(n, "fmaxnm_4s")) __asm__ volatile("fmaxnm v2.4s, v0.4s, v1.4s" ::: "v2");
    else if (streq(n, "fminnm_4s")) __asm__ volatile("fminnm v2.4s, v0.4s, v1.4s" ::: "v2");
    else if (streq(n, "fadd_2d")) __asm__ volatile("fadd v2.2d, v0.2d, v1.2d" ::: "v2");
    else if (streq(n, "fmla_2d")) __asm__ volatile("fmla v2.2d, v0.2d, v1.2d" ::: "v2");
    __asm__ volatile("fmov %0, d2\n mov %1, v2.d[1]" : "=r"(lo), "=r"(hi));
    res.lo = lo; res.hi = hi; res.flags = read_flags();
    return res;
  }
  if (streq(n, "fadd_s")) S2("fadd s2, s0, s1");
  else if (streq(n, "fadd_d")) D2("fadd d2, d0, d1");
  else if (streq(n, "fsub_s")) S2("fsub s2, s0, s1");
  else if (streq(n, "fsub_d")) D2("fsub d2, d0, d1");
  else if (streq(n, "fmul_s")) S2("fmul s2, s0, s1");
  else if (streq(n, "fmul_d")) D2("fmul d2, d0, d1");
  else if (streq(n, "fdiv_s")) S2("fdiv s2, s0, s1");
  else if (streq(n, "fdiv_d")) D2("fdiv d2, d0, d1");
  else if (streq(n, "fsqrt_s")) S2("fsqrt s2, s0");
  else if (streq(n, "fsqrt_d")) D2("fsqrt d2, d0");
  else if (streq(n, "fmaxnm_s")) S2("fmaxnm s2, s0, s1");
  else if (streq(n, "fmaxnm_d")) D2("fmaxnm d2, d0, d1");
  else if (streq(n, "fminnm_s")) S2("fminnm s2, s0, s1");
  else if (streq(n, "fminnm_d")) D2("fminnm d2, d0, d1");
  else if (streq(n, "fmax_s")) S2("fmax s2, s0, s1");
  else if (streq(n, "fmax_d")) D2("fmax d2, d0, d1");
  else if (streq(n, "fmin_s")) S2("fmin s2, s0, s1");
  else if (streq(n, "fmin_d")) D2("fmin d2, d0, d1");
  else if (streq(n, "fmadd_s"))  // d = c + a*b
    __asm__ volatile("fmov s0, %w1\n fmov s1, %w2\n fmov s3, %w3\n fmadd s2, s0, s1, s3\n fmov %w0, s2" : "=r"(r32) : "r"((u32)a), "r"((u32)b), "r"((u32)c) : "v0", "v1", "v2", "v3");
  else if (streq(n, "fmadd_d"))
    __asm__ volatile("fmov d0, %1\n fmov d1, %2\n fmov d3, %3\n fmadd d2, d0, d1, d3\n fmov %0, d2" : "=r"(r64) : "r"(a), "r"(b), "r"(c) : "v0", "v1", "v2", "v3");
  else if (streq(n, "fcvtzs_ws")) __asm__ volatile("fmov s0, %w1\n fcvtzs %w0, s0" : "=r"(r32) : "r"((u32)a) : "v0");
  else if (streq(n, "fcvtzs_xd")) __asm__ volatile("fmov d0, %1\n fcvtzs %0, d0" : "=r"(r64) : "r"(a) : "v0");
  else if (streq(n, "fcvtzs_xs")) __asm__ volatile("fmov s0, %w1\n fcvtzs %0, s0" : "=r"(r64) : "r"((u32)a) : "v0");
  else if (streq(n, "fcvtzs_wd")) __asm__ volatile("fmov d0, %1\n fcvtzs %w0, d0" : "=r"(r32) : "r"(a) : "v0");
  else if (streq(n, "fcvtzu_ws")) __asm__ volatile("fmov s0, %w1\n fcvtzu %w0, s0" : "=r"(r32) : "r"((u32)a) : "v0");
  else if (streq(n, "scvtf_sx")) __asm__ volatile("scvtf s0, %1\n fmov %w0, s0" : "=r"(r32) : "r"(a) : "v0");
  else if (streq(n, "scvtf_dx")) __asm__ volatile("scvtf d0, %1\n fmov %0, d0" : "=r"(r64) : "r"(a) : "v0");
  else if (streq(n, "fcvt_ds")) __asm__ volatile("fmov s0, %w1\n fcvt d0, s0\n fmov %0, d0" : "=r"(r64) : "r"((u32)a) : "v0");
  else if (streq(n, "fcvt_sd")) __asm__ volatile("fmov d0, %1\n fcvt s0, d0\n fmov %w0, s0" : "=r"(r32) : "r"(a) : "v0");
  else if (streq(n, "fabs_s")) S2("fabs s2, s0");
  else if (streq(n, "fneg_d")) D2("fneg d2, d0");
  else if (streq(n, "fcmp_s")) __asm__ volatile("fmov s0, %w1\n fmov s1, %w2\n fcmp s0, s1\n mrs %0, nzcv" : "=r"(r64) : "r"((u32)a), "r"((u32)b) : "v0", "v1", "cc");
  else if (streq(n, "fcmp_d")) __asm__ volatile("fmov d0, %1\n fmov d1, %2\n fcmp d0, d1\n mrs %0, nzcv" : "=r"(r64) : "r"(a), "r"(b) : "v0", "v1", "cc");
  else if (streq(n, "fcmpe_s")) __asm__ volatile("fmov s0, %w1\n fmov s1, %w2\n fcmpe s0, s1\n mrs %0, nzcv" : "=r"(r64) : "r"((u32)a), "r"((u32)b) : "v0", "v1", "cc");
  if (streq(n, "fcmp_s") || streq(n, "fcmp_d") || streq(n, "fcmpe_s")) r64 >>= 28;
  res.lo = r64 ? r64 : r32;
  res.flags = read_flags();
  return res;
}
#else  // ------------------------------------------------ LoongArch lowering
// Proposed lowering: plain native instruction; flags from FCSR Flags[20:16]
// (I U O Z V) remapped to ARM order (IOC DZC OFC UFC IXC).
static inline void clear_fcsr(void) { __asm__ volatile("movgr2fcsr $fcsr0, $zero"); }
static inline u32 read_flags(void) {
  u32 v; __asm__ volatile("movfcsr2gr %0, $fcsr0" : "=r"(v));
  u32 f = (v >> 16) & 0x1f;  // I=0 U=1 O=2 Z=3 V=4
  return ((f >> 4) & 1) | (((f >> 3) & 1) << 1) | (((f >> 2) & 1) << 2) | (((f >> 1) & 1) << 3) | ((f & 1) << 4);
}
#define S2(insn) __asm__ volatile("movgr2fr.w $fa0, %1\n movgr2fr.w $fa1, %2\n " insn "\n movfr2gr.s %0, $fa2" : "=r"(r32) : "r"((u32)a), "r"((u32)b) : "$fa0", "$fa1", "$fa2")
#define D2(insn) __asm__ volatile("movgr2fr.d $fa0, %1\n movgr2fr.d $fa1, %2\n " insn "\n movfr2gr.d %0, $fa2" : "=r"(r64) : "r"(a), "r"(b) : "$fa0", "$fa1", "$fa2")
static Result eval(const Op* op, u64 a, u64 b, u64 c, u64 a2, u64 b2, u64 c2) {
  Result res = {0, 0, 0};
  u32 r32 = 0; u64 r64 = 0;
  const char* n = op->name;
  clear_fcsr();
  if (op->vector) {
    u64 in[6] = {a, a2, b, b2, c, c2}, out[2];
    __asm__ volatile("vld $vr0, %0, 0\n vld $vr1, %0, 16\n vld $vr2, %0, 32" :: "r"(in) : "$vr0", "$vr1", "$vr2", "memory");
    if (streq(n, "fadd_4s")) __asm__ volatile("vfadd.s $vr2, $vr0, $vr1" ::: "$vr2");
    else if (streq(n, "fmul_4s")) __asm__ volatile("vfmul.s $vr2, $vr0, $vr1" ::: "$vr2");
    else if (streq(n, "fmla_4s")) __asm__ volatile("vfmadd.s $vr2, $vr0, $vr1, $vr2" ::: "$vr2");
    else if (streq(n, "fmaxnm_4s")) __asm__ volatile("vfmax.s $vr2, $vr0, $vr1" ::: "$vr2");
    else if (streq(n, "fminnm_4s")) __asm__ volatile("vfmin.s $vr2, $vr0, $vr1" ::: "$vr2");
    else if (streq(n, "fadd_2d")) __asm__ volatile("vfadd.d $vr2, $vr0, $vr1" ::: "$vr2");
    else if (streq(n, "fmla_2d")) __asm__ volatile("vfmadd.d $vr2, $vr0, $vr1, $vr2" ::: "$vr2");
    __asm__ volatile("vst $vr2, %0, 0" :: "r"(out) : "memory");
    res.lo = out[0]; res.hi = out[1]; res.flags = read_flags();
    return res;
  }
  if (streq(n, "fadd_s")) S2("fadd.s $fa2, $fa0, $fa1");
  else if (streq(n, "fadd_d")) D2("fadd.d $fa2, $fa0, $fa1");
  else if (streq(n, "fsub_s")) S2("fsub.s $fa2, $fa0, $fa1");
  else if (streq(n, "fsub_d")) D2("fsub.d $fa2, $fa0, $fa1");
  else if (streq(n, "fmul_s")) S2("fmul.s $fa2, $fa0, $fa1");
  else if (streq(n, "fmul_d")) D2("fmul.d $fa2, $fa0, $fa1");
  else if (streq(n, "fdiv_s")) S2("fdiv.s $fa2, $fa0, $fa1");
  else if (streq(n, "fdiv_d")) D2("fdiv.d $fa2, $fa0, $fa1");
  else if (streq(n, "fsqrt_s")) S2("fsqrt.s $fa2, $fa0");
  else if (streq(n, "fsqrt_d")) D2("fsqrt.d $fa2, $fa0");
  else if (streq(n, "fmaxnm_s")) S2("fmax.s $fa2, $fa0, $fa1");
  else if (streq(n, "fmaxnm_d")) D2("fmax.d $fa2, $fa0, $fa1");
  else if (streq(n, "fminnm_s")) S2("fmin.s $fa2, $fa0, $fa1");
  else if (streq(n, "fminnm_d")) D2("fmin.d $fa2, $fa0, $fa1");
  else if (streq(n, "fmax_s")) S2("fmax.s $fa2, $fa0, $fa1");  // expected to differ on NaN only
  else if (streq(n, "fmax_d")) D2("fmax.d $fa2, $fa0, $fa1");
  else if (streq(n, "fmin_s")) S2("fmin.s $fa2, $fa0, $fa1");
  else if (streq(n, "fmin_d")) D2("fmin.d $fa2, $fa0, $fa1");
  else if (streq(n, "fmadd_s"))
    __asm__ volatile("movgr2fr.w $fa0, %1\n movgr2fr.w $fa1, %2\n movgr2fr.w $fa3, %3\n fmadd.s $fa2, $fa0, $fa1, $fa3\n movfr2gr.s %0, $fa2" : "=r"(r32) : "r"((u32)a), "r"((u32)b), "r"((u32)c) : "$fa0", "$fa1", "$fa2", "$fa3");
  else if (streq(n, "fmadd_d"))
    __asm__ volatile("movgr2fr.d $fa0, %1\n movgr2fr.d $fa1, %2\n movgr2fr.d $fa3, %3\n fmadd.d $fa2, $fa0, $fa1, $fa3\n movfr2gr.d %0, $fa2" : "=r"(r64) : "r"(a), "r"(b), "r"(c) : "$fa0", "$fa1", "$fa2", "$fa3");
  else if (streq(n, "fcvtzs_ws")) __asm__ volatile("movgr2fr.w $fa0, %1\n ftintrz.w.s $fa1, $fa0\n movfr2gr.s %0, $fa1" : "=r"(r32) : "r"((u32)a) : "$fa0", "$fa1");
  else if (streq(n, "fcvtzs_xd")) __asm__ volatile("movgr2fr.d $fa0, %1\n ftintrz.l.d $fa1, $fa0\n movfr2gr.d %0, $fa1" : "=r"(r64) : "r"(a) : "$fa0", "$fa1");
  else if (streq(n, "fcvtzs_xs")) __asm__ volatile("movgr2fr.w $fa0, %1\n ftintrz.l.s $fa1, $fa0\n movfr2gr.d %0, $fa1" : "=r"(r64) : "r"((u32)a) : "$fa0", "$fa1");
  else if (streq(n, "fcvtzs_wd")) __asm__ volatile("movgr2fr.d $fa0, %1\n ftintrz.w.d $fa1, $fa0\n movfr2gr.s %0, $fa1" : "=r"(r32) : "r"(a) : "$fa0", "$fa1");
  else if (streq(n, "fcvtzu_ws")) {
    // Lowering: 64-bit signed truncation, clamp to [0, 2^32-1]; NaN -> 0.
    // Out-of-range (including negative <= -1) raises IOC only, like ARM.
    long long v;
    __asm__ volatile("movgr2fr.w $fa0, %1\n ftintrz.l.s $fa1, $fa0\n movfr2gr.d %0, $fa1" : "=r"(v) : "r"((u32)a) : "$fa0", "$fa1");
    u32 f = read_flags();
    unsigned k = cls(a, 32);
    if (k >= 4) { r32 = 0; }
    else if (v < 0 || v > 0xffffffffLL || (k == 3)) {
      int neg = (a >> 31) & 1;
      int small_neg = neg && v == 0 && k != 3;  // (-1, 0): ARM gives 0 with IXC
      if (!small_neg) { r32 = neg ? 0 : 0xffffffffu; f = 1; }
      else r32 = 0;
    } else r32 = (u32)v;
    res.lo = r32; res.flags = f;
    return res;
  }
  else if (streq(n, "scvtf_sx")) __asm__ volatile("movgr2fr.d $fa0, %1\n ffint.s.l $fa1, $fa0\n movfr2gr.s %0, $fa1" : "=r"(r32) : "r"(a) : "$fa0", "$fa1");
  else if (streq(n, "scvtf_dx")) __asm__ volatile("movgr2fr.d $fa0, %1\n ffint.d.l $fa1, $fa0\n movfr2gr.d %0, $fa1" : "=r"(r64) : "r"(a) : "$fa0", "$fa1");
  else if (streq(n, "fcvt_ds")) __asm__ volatile("movgr2fr.w $fa0, %1\n fcvt.d.s $fa1, $fa0\n movfr2gr.d %0, $fa1" : "=r"(r64) : "r"((u32)a) : "$fa0", "$fa1");
  else if (streq(n, "fcvt_sd")) __asm__ volatile("movgr2fr.d $fa0, %1\n fcvt.s.d $fa1, $fa0\n movfr2gr.s %0, $fa1" : "=r"(r32) : "r"(a) : "$fa0", "$fa1");
  else if (streq(n, "fabs_s")) { r32 = (u32)a & 0x7fffffffu; }  // bit operation, no flags
  else if (streq(n, "fneg_d")) { r64 = a ^ 0x8000000000000000ULL; }
  else if (streq(n, "fcmp_s") || streq(n, "fcmp_d") || streq(n, "fcmpe_s")) {
    // NZCV: unordered 0011, equal 0110, less 1000, greater 0010.
    long un, eq, lt;
    if (streq(n, "fcmp_d"))
      __asm__ volatile("movgr2fr.d $fa0, %3\n movgr2fr.d $fa1, %4\n fcmp.cun.d $fcc0, $fa0, $fa1\n movcf2gr %0, $fcc0\n fcmp.ceq.d $fcc0, $fa0, $fa1\n movcf2gr %1, $fcc0\n fcmp.clt.d $fcc0, $fa0, $fa1\n movcf2gr %2, $fcc0" : "=&r"(un), "=&r"(eq), "=&r"(lt) : "r"(a), "r"(b) : "$fa0", "$fa1", "$fcc0");
    else if (streq(n, "fcmp_s"))
      __asm__ volatile("movgr2fr.w $fa0, %3\n movgr2fr.w $fa1, %4\n fcmp.cun.s $fcc0, $fa0, $fa1\n movcf2gr %0, $fcc0\n fcmp.ceq.s $fcc0, $fa0, $fa1\n movcf2gr %1, $fcc0\n fcmp.clt.s $fcc0, $fa0, $fa1\n movcf2gr %2, $fcc0" : "=&r"(un), "=&r"(eq), "=&r"(lt) : "r"((u32)a), "r"((u32)b) : "$fa0", "$fa1", "$fcc0");
    else  // signaling compare: any NaN raises invalid
      __asm__ volatile("movgr2fr.w $fa0, %3\n movgr2fr.w $fa1, %4\n fcmp.sun.s $fcc0, $fa0, $fa1\n movcf2gr %0, $fcc0\n fcmp.ceq.s $fcc0, $fa0, $fa1\n movcf2gr %1, $fcc0\n fcmp.clt.s $fcc0, $fa0, $fa1\n movcf2gr %2, $fcc0" : "=&r"(un), "=&r"(eq), "=&r"(lt) : "r"((u32)a), "r"((u32)b) : "$fa0", "$fa1", "$fcc0");
    r64 = un ? 3 : eq ? 6 : lt ? 8 : 2;
  }
  res.lo = r64 ? r64 : r32;
  res.flags = read_flags();
  return res;
}
#endif


// Known, documented deviations of the plain native lowering (see FP_POLICY_DESIGN):
//  1. FMAX/FMIN (non-NM): host returns the number when one operand is a NaN.
//  2. FMA: inf*0 with a quiet-NaN addend -> ARM default NaN + IOC, host keeps the addend.
//  3. Flags only: UFC differs (ARM detects tininess before rounding).
static int lane_inf_zero_nan(u64 a, u64 b, u64 c, int width) {
  unsigned ca = cls(a, width), cb = cls(b, width), cc = cls(c, width);
  return ((ca == 3 && cb == 0) || (ca == 0 && cb == 3)) && cc >= 4;
}
static int any_lane_inf_zero_nan(const Op* op, u64 a, u64 b, u64 c, u64 a2, u64 b2, u64 c2) {
  if (!op->vector) return lane_inf_zero_nan(a, b, c, op->width);
  if (op->width == 64) return lane_inf_zero_nan(a, b, c, 64) || lane_inf_zero_nan(a2, b2, c2, 64);
  u64 av[2] = {a, a2}, bv[2] = {b, b2}, cv[2] = {c, c2};
  for (int i = 0; i < 2; ++i)
    for (int h = 0; h < 2; ++h)
      if (lane_inf_zero_nan((av[i] >> (32 * h)) & 0xffffffffu, (bv[i] >> (32 * h)) & 0xffffffffu,
                            (cv[i] >> (32 * h)) & 0xffffffffu, 32))
        return 1;
  return 0;
}
static int explained(const Op* op, u64 a, u64 b, u64 c, u64 a2, u64 b2, u64 c2, Result ref, Result got) {
  const char* n = op->name;
  int vbad = got.lo != ref.lo || got.hi != ref.hi;
  if (streq(n, "fmax_s") || streq(n, "fmax_d") || streq(n, "fmin_s") || streq(n, "fmin_d"))
    return cls(a, op->width) >= 4 || cls(b, op->width) >= 4;
  if (streq(n, "fmadd_s") || streq(n, "fmadd_d") || streq(n, "fmla_4s") || streq(n, "fmla_2d")) {
    if (any_lane_inf_zero_nan(op, a, b, c, a2, b2, c2)) return 1;
    return !vbad && (ref.flags ^ got.flags) == 0x08;
  }
  return 0;
}

// ---------------------------------------------------------------- driver
static char buf_space[1 << 20];
static long buf_pos;

int main_(int argc, char** argv) {
  if (argc < 3) { puts_("usage: SEED COUNT [ref.bin]\n"); return 2; }
  u64 seed = atou(argv[1]), count = atou(argv[2]);
#if defined(__aarch64__)
  for (int o = 0; o < kNumOps; ++o) {
    rng_state = seed * 0x9E3779B97F4A7C15ULL + o + 1;
    for (u64 i = 0; i < count; ++i) {
      const Op* op = &kOps[o];
      u64 a = gen(op->width), b = gen(op->width), c = gen(op->width);
      u64 a2 = gen(op->width), b2 = gen(op->width), c2 = gen(op->width);
      if (op->vector && op->width == 32) {
        a |= gen(32) << 32; b |= gen(32) << 32; c |= gen(32) << 32;
        a2 |= gen(32) << 32; b2 |= gen(32) << 32; c2 |= gen(32) << 32;
      }
      if (streq(op->name, "scvtf_sx") || streq(op->name, "scvtf_dx")) a = rnd() >> (rnd() & 63);
      Result r = eval(op, a, b, c, a2, b2, c2);
      if (buf_pos + 20 > (long)sizeof buf_space) { write_all(1, buf_space, buf_pos); buf_pos = 0; }
      memcpy(buf_space + buf_pos, &r.lo, 8);
      memcpy(buf_space + buf_pos + 8, &r.hi, 8);
      memcpy(buf_space + buf_pos + 16, &r.flags, 4);
      buf_pos += 20;
    }
  }
  write_all(1, buf_space, buf_pos);
  return 0;
#else
  if (argc < 4) { puts_("need ref.bin\n"); return 2; }
  int fd = sys4(kOpenat, -100, (long)argv[3], 0, 0);
  if (fd < 0) { puts_("open failed\n"); return 2; }
  u64 total_bad = 0;
  for (int o = 0; o < kNumOps; ++o) {
    const Op* op = &kOps[o];
    rng_state = seed * 0x9E3779B97F4A7C15ULL + o + 1;
    u64 bad_value = 0, bad_flags = 0, shown = 0, unexplained = 0, shown_unexplained = 0;
    u64 hist[6 * 6 * 6] = {0};
    for (u64 i = 0; i < count; ++i) {
      u64 a = gen(op->width), b = gen(op->width), c = gen(op->width);
      u64 a2 = gen(op->width), b2 = gen(op->width), c2 = gen(op->width);
      if (op->vector && op->width == 32) {
        a |= gen(32) << 32; b |= gen(32) << 32; c |= gen(32) << 32;
        a2 |= gen(32) << 32; b2 |= gen(32) << 32; c2 |= gen(32) << 32;
      }
      if (streq(op->name, "scvtf_sx") || streq(op->name, "scvtf_dx")) a = rnd() >> (rnd() & 63);
      char rec[20];
      read_all(fd, rec, 20);
      Result ref; memcpy(&ref.lo, rec, 8); memcpy(&ref.hi, rec + 8, 8); memcpy(&ref.flags, rec + 16, 4);
      Result got = eval(op, a, b, c, a2, b2, c2);
      int vbad = got.lo != ref.lo || got.hi != ref.hi, fbad = got.flags != ref.flags;
      if (vbad) ++bad_value;
      if (fbad) ++bad_flags;
      if ((vbad || fbad) && !explained(op, a, b, c, a2, b2, c2, ref, got)) {
        ++unexplained;
        if (shown_unexplained++ < 4) {
          puts_("  UNEXPLAINED "); puts_(op->name);
          puts_(" a="); putu(a, 16, 1); puts_(" b="); putu(b, 16, 1); puts_(" c="); putu(c, 16, 1);
          puts_(" ref="); putu(ref.lo, 16, 1); puts_(":"); putu(ref.hi, 16, 1); puts_(" f="); putu(ref.flags, 2, 5);
          puts_(" got="); putu(got.lo, 16, 1); puts_(":"); putu(got.hi, 16, 1); puts_(" f="); putu(got.flags, 2, 5); puts_("\n");
        }
      }
      if (vbad || fbad) {
        unsigned ca = cls(a & (op->width == 32 ? 0xffffffffu : ~0ULL), op->width);
        unsigned cb = cls(b & (op->width == 32 ? 0xffffffffu : ~0ULL), op->width);
        unsigned cc = cls(c & (op->width == 32 ? 0xffffffffu : ~0ULL), op->width);
        ++hist[ca * 36 + cb * 6 + cc];
        if (shown < 4) {
          ++shown;
          puts_("  "); puts_(op->name); puts_(vbad ? " VALUE" : " FLAGS");
          puts_(" a="); putu(a, 16, 1); puts_(" b="); putu(b, 16, 1); puts_(" c="); putu(c, 16, 1);
          puts_(" ref="); putu(ref.lo, 16, 1); puts_(":"); putu(ref.hi, 16, 1); puts_(" f="); putu(ref.flags, 2, 5);
          puts_(" got="); putu(got.lo, 16, 1); puts_(":"); putu(got.hi, 16, 1); puts_(" f="); putu(got.flags, 2, 5); puts_("\n");
        }
      }
    }
    total_bad += unexplained;
    puts_("OP "); puts_(op->name); puts_(" n="); putu(count, 10, 1);
    puts_(" value_mismatch="); putu(bad_value, 10, 1); puts_(" flag_mismatch="); putu(bad_flags, 10, 1); puts_(" unexplained="); putu(unexplained, 10, 1); puts_("\n");
    if (bad_value || bad_flags) {
      static const char* names[6] = {"zero", "sub", "norm", "inf", "qnan", "snan"};
      for (int k = 0; k < 216; ++k)
        if (hist[k]) {
          puts_("    classes(a,b,c)="); puts_(names[k / 36]); puts_(","); puts_(names[(k / 6) % 6]); puts_(",");
          puts_(names[k % 6]); puts_(" count="); putu(hist[k], 10, 1); puts_("\n");
        }
    }
  }
  sys3(kClose, fd, 0, 0);
  puts_(total_bad ? "RESULT unexplained mismatches present\n" : "RESULT all mismatches are documented deviations\n");
  return 0;
#endif
}

// Freestanding entry: argc/argv from the initial stack.
__attribute__((used)) void start_c(long* sp) {
  int argc = (int)sp[0];
  char** argv = (char**)(sp + 1);
  sys3(kExit, main_(argc, argv), 0, 0);
}
#if defined(__aarch64__)
__asm__(".globl _start\n_start:\n mov x0, sp\n bl start_c\n");
#else
__asm__(".globl _start\n_start:\n move $a0, $sp\n bl start_c\n");
#endif
