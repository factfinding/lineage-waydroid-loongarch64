// Which FP16 instructions run under Berberis, and what they return.
#include <setjmp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static sigjmp_buf g_jump;
static void on_signal(int sig) { siglongjmp(g_jump, sig); }

#define TRY(name, ...)                                     \
  do {                                                      \
    int sig = sigsetjmp(g_jump, 1);                         \
    if (sig) {                                              \
      printf("%-28s SIGNAL %d\n", name, sig);               \
    } else {                                                \
      __VA_ARGS__;                                          \
    }                                                       \
  } while (0)

int main(void) {
  struct sigaction sa;
  memset(&sa, 0, sizeof(sa));
  sa.sa_handler = on_signal;
  sigaction(SIGILL, &sa, NULL);
  static const uint16_t a[8] = {0x3c00, 0x3555, 0x7bff, 0x0001, 0x03ff, 0xc500, 0x3e00, 0x1400};
  static const uint16_t b[8] = {0x3c01, 0x1001, 0x7bff, 0x0001, 0x0001, 0x4900, 0x2e66, 0x93ff};
  // RNE references (computed exactly offline for these inputs).
  uint16_t r[8];
  TRY("fmov h0, w0", {
    uint32_t w;
    __asm__ volatile("fmov h0, %w1\n fmov %w0, h0" : "=r"(w) : "r"(0x3c00) : "v0");
    printf("%-28s ok 0x%04x\n", "fmov h0, w0 / w0, h0", w);
  });
  TRY("ldr h; fadd h; str h", {
    uint16_t out;
    __asm__ volatile("ldr h1, [%1]\n ldr h2, [%2]\n fadd h0, h1, h2\n str h0, [%0]"
                     : : "r"(&out), "r"(&a[1]), "r"(&b[1]) : "v0", "v1", "v2", "memory");
    printf("%-28s ok 0x%04x (expect 0x3556)\n", "fadd h (scalar)", out);
  });
  TRY("ldr s; fcvt h, s; str h", {
    uint16_t out;
    float f = 3.14159f;
    __asm__ volatile("ldr s1, [%1]\n fcvt h0, s1\n str h0, [%0]" : : "r"(&out), "r"(&f) : "v0", "v1", "memory");
    printf("%-28s ok 0x%04x (expect 0x4248)\n", "fcvt h, s", out);
  });
  TRY("fcvtn .4h", {
    float f[4] = {3.14159f, 1.0f, 0x1.002p0f, 0x1.003p0f};
    uint16_t out[4];
    __asm__ volatile("ld1 {v1.4s}, [%1]\n fcvtn v0.4h, v1.4s\n st1 {v0.4h}, [%0]" : : "r"(out), "r"(f)
                     : "v0", "v1", "memory");
    printf("%-28s ok %04x %04x %04x %04x (expect 4248 3c00 3c00 3c02)\n", "fcvtn .4h", out[0], out[1], out[2],
           out[3]);
  });
  TRY("fmul .8h", {
    __asm__ volatile("ld1 {v1.8h}, [%1]\n ld1 {v2.8h}, [%2]\n fmul v0.8h, v1.8h, v2.8h\n st1 {v0.8h}, [%0]"
                     : : "r"(r), "r"(a), "r"(b) : "v0", "v1", "v2", "memory");
    printf("%-28s ok", "fmul .8h");
    for (int i = 0; i < 8; ++i) printf(" %04x", r[i]);
    printf("\n%-28s    3c01 0959 7c00 0000 0000 d2a0 3123 8bfe\n", "  expected (RNE)");
  });
  TRY("fadd .8h", {
    __asm__ volatile("ld1 {v1.8h}, [%1]\n ld1 {v2.8h}, [%2]\n fadd v0.8h, v1.8h, v2.8h\n st1 {v0.8h}, [%0]"
                     : : "r"(r), "r"(a), "r"(b) : "v0", "v1", "v2", "memory");
    printf("%-28s ok", "fadd .8h");
    for (int i = 0; i < 8; ++i) printf(" %04x", r[i]);
    printf("\n");
  });
  return 0;
}
