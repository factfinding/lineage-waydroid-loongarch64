// Runs one transition_replica.S variant: replica VARIANT ITERATIONS.
// Prints the wall time per iteration; run under perf stat for cycles.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define VARIANTS(X) \
  X(base) X(noslot) X(nopoll) X(nostate) X(noframe) X(nolbt) X(nogmem) \
  X(onlyslot) X(onlystate) X(onlylbt) X(onlygmem) X(min) \
  X(slotload) X(slotreg) X(onlyslotload) X(onlyslotreg) X(foldgmem) X(slotload_foldgmem) \
  X(hot) X(hot_noslot) X(hot_slotreg) X(hot_slotload) X(hot_indep) X(hot_literal)
#define DECLARE(n) uint64_t replica_##n(uint64_t*, uint64_t, uint64_t*, uint64_t*);
VARIANTS(DECLARE)
#define ENTRY(n) {#n, replica_##n},
static const struct {
  const char* name;
  uint64_t (*run)(uint64_t*, uint64_t, uint64_t*, uint64_t*);
} kVariants[] = {VARIANTS(ENTRY)};

int main(int argc, char** argv) {
  if (argc != 3) return 2;
  const uint64_t n = strtoull(argv[2], NULL, 0);
  static uint64_t state[128], cells[64], stack[8];
  stack[1] = 0x1000000;  // the popped x30: the call site's guest PC
  state[264 / 8] = (uint64_t)stack;
  for (size_t i = 0; i < sizeof(kVariants) / sizeof(kVariants[0]); ++i) {
    if (strcmp(argv[1], kVariants[i].name)) continue;
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    kVariants[i].run(state, n, cells, stack);
    clock_gettime(CLOCK_MONOTONIC, &b);
    const double ns = (b.tv_sec - a.tv_sec) * 1e9 + (b.tv_nsec - a.tv_nsec);
    printf("%s %.3f ns/iter\n", argv[1], ns / n);
    return 0;
  }
  return 2;
}
