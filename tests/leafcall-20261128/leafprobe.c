// berberis.leaf_host_calls end-to-end probe (guest ARM64, Android). Calls the
// eight audited libc leaves through the proxied libc and checks them against
// byte loops, probes the NULL-page recovery, and repeats calls while a
// high-rate timer signal interrupts them. Build with -fno-builtin so every
// call below reaches libc and the reference loops stay loops.
//
// Output is deterministic (except the "signals" count line), so runs with
// BERBERIS_LEAF_HOST_CALLS=0 and =1 can be compared with diff.
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <unistd.h>

#define N 512
static unsigned char a[N + 64], b[N + 64], c[N + 64], d[N + 64];
static unsigned long failures;

static void fill(unsigned char* p, size_t n, unsigned seed) {
  for (size_t i = 0; i < n; ++i) p[i] = (unsigned char)(seed * 131 + i * 29 + (i >> 3));
}
static void* ref_memmove(void* dst, const void* src, size_t n) {
  unsigned char* d8 = dst;
  const unsigned char* s8 = src;
  if (d8 < s8)
    for (size_t i = 0; i < n; ++i) d8[i] = s8[i];
  else
    for (size_t i = n; i-- > 0;) d8[i] = s8[i];
  return dst;
}
static void* ref_memset(void* dst, int v, size_t n) {
  unsigned char* d8 = dst;
  for (size_t i = 0; i < n; ++i) d8[i] = (unsigned char)v;
  return dst;
}
static int sign(int v) { return (v > 0) - (v < 0); }
static int ref_memcmp(const void* x, const void* y, size_t n) {
  const unsigned char *p = x, *q = y;
  for (size_t i = 0; i < n; ++i)
    if (p[i] != q[i]) return p[i] < q[i] ? -1 : 1;
  return 0;
}
static size_t ref_strnlen(const char* s, size_t n) {
  size_t i = 0;
  while (i < n && s[i]) ++i;
  return i;
}
static int ref_strncmp(const char* x, const char* y, size_t n) {
  for (size_t i = 0; i < n; ++i) {
    unsigned char p = (unsigned char)x[i], q = (unsigned char)y[i];
    if (p != q) return p < q ? -1 : 1;
    if (!p) return 0;
  }
  return 0;
}
static void check(int ok, const char* what, size_t i, size_t j, size_t n) {
  if (!ok && failures++ < 20) printf("FAIL %s i=%zu j=%zu n=%zu\n", what, i, j, n);
}

// One pass over offsets and sizes; returns the number of calls made.
static unsigned long pass(unsigned seed) {
  unsigned long calls = 0;
  for (size_t i = 0; i < 16; ++i)
    for (size_t j = 0; j < 16; j += 3)
      for (size_t n = 0; n <= 300; n += (n < 70 ? 1 : 23)) {
        fill(a, sizeof a, seed + 1);
        fill(b, sizeof b, seed + 2);
        memcpy(c, a, sizeof c);
        check(memcpy(a + i, b + j, n) == a + i, "memcpy-ret", i, j, n);
        ref_memmove(c + i, b + j, n);
        check(ref_memcmp(a, c, sizeof a) == 0, "memcpy", i, j, n);
        check(memmove(a + i, a + j, n) == a + i, "memmove-ret", i, j, n);
        ref_memmove(c + i, c + j, n);
        check(ref_memcmp(a, c, sizeof a) == 0, "memmove", i, j, n);
        int v = (int)(0xffffff00u | (seed + n));
        check(memset(a + j, v, n) == a + j, "memset-ret", i, j, n);
        ref_memset(c + j, v, n);
        check(ref_memcmp(a, c, sizeof a) == 0, "memset", i, j, n);
        memcpy(d, a, sizeof d);
        if (n) d[j + n - 1 - (seed % (n ? n : 1))] ^= (unsigned char)(1 + seed % 255);
        check(sign(memcmp(a + j, d + j, n)) == ref_memcmp(a + j, d + j, n), "memcmp", i, j, n);
        a[i + n] = 0;
        memcpy(d, a, sizeof d);
        if (n && seed % 3) d[i + (seed % n)] = (unsigned char)(d[i + (seed % n)] + 1);
        check(strlen((char*)a + i) == ref_strnlen((char*)a + i, (size_t)-1), "strlen", i, j, n);
        check(strnlen((char*)a + i, j * 7) == ref_strnlen((char*)a + i, j * 7), "strnlen", i, j, n);
        check(sign(strcmp((char*)a + i, (char*)d + i)) ==
                  ref_strncmp((char*)a + i, (char*)d + i, (size_t)-1),
              "strcmp", i, j, n);
        check(sign(strncmp((char*)a + i, (char*)d + i, j * 5)) ==
                  ref_strncmp((char*)a + i, (char*)d + i, j * 5),
              "strncmp", i, j, n);
        calls += 8;
      }
  return calls;
}

static volatile sig_atomic_t signals;
static void on_timer(int sig) {
  (void)sig;
  ++signals;
  // The handler runs between leaf calls of the interrupted code; it calls one too.
  static char buf[16];
  memcpy(buf, "in handler", 11);
  if (strlen(buf) != 10) _exit(3);
}

static void on_segv(int sig) {
  (void)sig;
  // Reached only if the NULL-page recovery did not take the fault.
  static const char msg[] = "guest SIGSEGV handler reached\n";
  write(1, msg, sizeof msg - 1);
  _exit(4);
}

// Sections: argv[1] contains "c" (checks), "n" (NULL probes), "s" (signals),
// "l" (long signal phase); default "cns".
int main(int argc, char** argv) {
  setvbuf(stdout, NULL, _IONBF, 0);
  const char* sections = argc > 1 ? argv[1] : "cns";
  unsigned long calls = 0;
  if (strchr(sections, 'c')) {
    for (unsigned seed = 0; seed < 4; ++seed) calls += pass(seed);
    printf("checked %lu calls, failures %lu\n", calls, failures);
  }

  // NULL-page probes: the call is abandoned, x0 keeps its value (so an int
  // result is its low half), and the program continues after the call. A
  // guest SIGSEGV handler makes Berberis install its host handler, as apps
  // (ART) always have one.
  if (strchr(sections, 'n')) {
    struct sigaction segv;
    memset(&segv, 0, sizeof segv);
    segv.sa_handler = on_segv;
    sigemptyset(&segv.sa_mask);
    sigaction(SIGSEGV, &segv, NULL);
    const char* volatile null_string = NULL;
    void* volatile null_pointer = NULL;
    printf("null strlen=%zu\n", strlen(null_string));
    printf("null memcpy-ret-is-dst=%d\n", memcpy(c, null_pointer, 8) == c);
    printf("null memset-ret-is-null=%d\n", memset(null_pointer, 0, 8) == NULL);
    // memcmp is forwarded too; strcmp is guest code, where NULL is a real
    // guest SIGSEGV, so it is not probed.
    printf("null memcmp=%d\n", memcmp(null_pointer, a, 4));
    printf("null probes done\n");
  }
  if (!strchr(sections, 's')) return failures ? 1 : 0;

  // Signals during leaf calls: a 50 us interval timer for a few seconds.
  struct sigaction action;
  memset(&action, 0, sizeof action);
  action.sa_handler = on_timer;
  sigemptyset(&action.sa_mask);
  sigaction(SIGALRM, &action, NULL);
  struct itimerval timer = {{0, 50}, {0, 50}};
  setitimer(ITIMER_REAL, &timer, NULL);
  unsigned long before = failures;
  unsigned long interrupted_calls = 0;
  for (unsigned seed = 10; seed < (strchr(sections, 'l') ? 30u : 14u); ++seed)
    interrupted_calls += pass(seed);
  struct itimerval off = {{0, 0}, {0, 0}};
  setitimer(ITIMER_REAL, &off, NULL);
  printf("interrupted: %lu calls, failures %lu, signals>0 %d\n", interrupted_calls,
         failures - before, signals > 0);
  fprintf(stderr, "signals %d\n", (int)signals);
  return failures ? 1 : 0;
}
