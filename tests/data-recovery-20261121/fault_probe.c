// End-to-end check of berberis.data_recovery through the production signal
// path: a hot loop with many live values faults on a PROT_NONE page at a
// chosen iteration; the guest SIGSEGV handler makes the page readable and the
// load is retried. A wrong restored register changes the result.
// Build: aarch64-linux-android29-clang -O2
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

static uint64_t* good;
static uint64_t* bad;
static uint64_t scratch[64];
static volatile int faults;

static void Handler(int sig, siginfo_t* info, void* context) {
  (void)sig;
  (void)context;
  if ((uint64_t*)info->si_addr < bad || (uint64_t*)info->si_addr >= bad + 512) _exit(3);
  ++faults;
  mprotect(bad, 4096, PROT_READ);
}

__attribute__((noinline)) static uint64_t Run(uint64_t n, uint64_t fault_at, double* fp) {
  uint64_t a = 1, b = 2, c = 3, d = 4, e = 5, f = 6, g = 7, h = 8;
  double x = 0.5;
  for (uint64_t i = 0; i < n; ++i) {
    const uint64_t* p = i == fault_at ? bad : good;
    a += b;
    b ^= c;
    c += d * 3;
    d += e >> 1;
    e ^= f + i;
    f += g;
    g += h ^ a;
    // Several accesses, so the region recovers through its table, not one
    // stub; the first one at the fault iteration faults.
    h += p[i & 511] + p[(i + 7) & 511] + i;
    scratch[i & 63] = a ^ h;
    x = x * 1.0000001 + (double)(h & 1023);
  }
  *fp = x;
  return a ^ b ^ c ^ d ^ e ^ f ^ g ^ h;
}

int main(void) {
  good = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  bad = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  for (unsigned i = 0; i < 512; ++i) good[i] = bad[i] = i * 0x9e3779b97f4a7c15ull;
  struct sigaction action;
  memset(&action, 0, sizeof(action));
  action.sa_sigaction = Handler;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  sigaction(SIGSEGV, &action, NULL);
  const uint64_t n = 200000;
  double reference_fp;
  const uint64_t reference = Run(n, n, &reference_fp);  // Warm up: no fault.
  unsigned failures = 0, runs = 0;
  const uint64_t points[] = {0, 1, 2, 7, 100, 511, 512, 4097, 99999, n - 1};
  for (unsigned round = 0; round < 20; ++round) {
    for (unsigned k = 0; k < sizeof(points) / sizeof(points[0]); ++k) {
      mprotect(bad, 4096, PROT_NONE);
      const int before = faults;
      double fp;
      const uint64_t result = Run(n, points[k], &fp);
      ++runs;
      if (result != reference || fp != reference_fp || faults != before + 1) {
        ++failures;
        if (failures < 10)
          printf("MISMATCH fault_at=%llu result=%llx want %llx fp=%a want %a faults=%d\n",
                 (unsigned long long)points[k], (unsigned long long)result,
                 (unsigned long long)reference, fp, reference_fp, faults - before);
      }
    }
  }
  printf("runs %u faults %d failures %u\n", runs, faults, failures);
  return failures ? 1 : 0;
}
