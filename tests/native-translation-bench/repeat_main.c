// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// First invocation plus two warm invocations, in the same process. Timers
// include the workload's setup/checks/printing, but exclude process/linker startup.
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int __real_main(int argc, char **argv);

static double seconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return t.tv_sec + t.tv_nsec * 1e-9;
}

int __wrap_main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    for (int i = 0; i < 3; ++i) {
        printf("BENCH_BEGIN %d\n", i);
        double start = seconds();
        int result = __real_main(argc, argv);
        double elapsed = seconds() - start;
        printf("BENCH_END %d %.9f %d\n", i, elapsed, result);
        if (result) return result;
    }
    return 0;
}
