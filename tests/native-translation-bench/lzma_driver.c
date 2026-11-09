// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Fixed corpus and single-threaded LZMA from LLVM's bundled 7zip sources.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "LzmaEnc.h"
#include "LzmaDec.h"

static void *allocate(void *p, size_t n) { (void)p; return malloc(n); }
static void release(void *p, void *v) { (void)p; free(v); }
static double seconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return t.tv_sec + t.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    int count = argc == 2 ? atoi(argv[1]) : 0;
    if (count < 1 || count > 10000) return 2;
    const size_t n = 256 * 1024;
    Byte *input = malloc(n), *packed = malloc(n * 2), *output = malloc(n);
    if (!input || !packed || !output) return 3;
    uint32_t state = 0x12345678, hash = 2166136261u;
    for (size_t i = 0; i < n; ++i) {
        state ^= state << 13; state ^= state >> 17; state ^= state << 5;
        input[i] = i % 256 < 96 ? state & 255 : (i / 13) % 23;
    }
    ISzAlloc allocator = {allocate, release};
    CLzmaEncProps props;
    LzmaEncProps_Init(&props);
    props.level = 5; props.dictSize = 1 << 18; props.numThreads = 1;
    double encode = 0, decode = 0;
    SizeT packed_n = 0;
    for (int r = 0; r < count; ++r) {
        Byte encoded_props[LZMA_PROPS_SIZE];
        SizeT props_n = sizeof(encoded_props);
        packed_n = n * 2;
        double start = seconds();
        int result = LzmaEncode(packed, &packed_n, input, n, &props, encoded_props,
                               &props_n, 1, NULL, &allocator, &allocator);
        encode += seconds() - start;
        if (result) return 3;
        SizeT output_n = n, consumed = packed_n;
        ELzmaStatus status;
        start = seconds();
        result = LzmaDecode(output, &output_n, packed, &consumed, encoded_props,
                            props_n, LZMA_FINISH_END, &status, &allocator);
        decode += seconds() - start;
        if (result || output_n != n || consumed != packed_n ||
            status != LZMA_STATUS_FINISHED_WITH_MARK || memcmp(input, output, n)) return 4;
        for (size_t i = 0; i < packed_n; ++i) hash = (hash ^ packed[i]) * 16777619u;
    }
    printf("CHECK lzma %zu %u\n", (size_t)packed_n, hash);
    printf("LZMA_TIME %.9f %.9f\n", encode, decode);
    free(input); free(packed); free(output);
    return 0;
}
