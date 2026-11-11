// Tight loop of one proxied host call, for perf attribution of the boundary.
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <stdio.h>
static char src[64] = "0123456789abcdef0123456789abcdef", dst[64];
int main(int argc, char** argv) {
  long n = argc > 1 ? atol(argv[1]) : 20000000;
  int use_clock = argc > 2 && argv[2][0] == 'c';
  unsigned long acc = 0;
  struct timespec ts;
  for (long i = 0; i < n; ++i) {
    if (use_clock) { clock_gettime(CLOCK_MONOTONIC, &ts); acc += ts.tv_nsec; }
    else { memcpy(dst, src + (i & 7), 16); acc += dst[3]; }
  }
  printf("%lu\n", acc & 0xff);
  return 0;
}
