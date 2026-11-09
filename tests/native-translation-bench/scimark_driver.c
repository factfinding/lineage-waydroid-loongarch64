// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Fixed-work adapter for unmodified upstream SciMark2-C algorithms.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "FFT.h"
#include "LU.h"
#include "SOR.h"
#include "SparseCompRow.h"
#include "MonteCarlo.h"

static double initial(int i) { return ((i * 37 + 17) % 1009) / 1024.0; }
static double sum(const double *x, int n) {
    double s = 0;
    for (int i = 0; i < n; ++i) s += x[i] * (1 + i % 7);
    return s;
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    const char *kind = argv[1];
    int count = atoi(argv[2]);
    if (count < 1 || count > 100000) return 2;
    double checksum = 0, error = 0;
    if (!strcmp(kind, "fft")) {
        double x[2048];
        for (int r = 0; r < count; ++r) {
            for (int i = 0; i < 2048; ++i) x[i] = initial(i);
            FFT_transform(2048, x);
            FFT_inverse(2048, x);
            for (int i = 0; i < 2048; ++i) error = fmax(error, fabs(x[i] - initial(i)));
            checksum += sum(x, 2048);
        }
        if (error > 1e-10) return 3;
    } else if (!strcmp(kind, "sor")) {
        double data[100][100], *rows[100];
        for (int i = 0; i < 100; ++i) rows[i] = data[i];
        for (int r = 0; r < count; ++r) {
            for (int i = 0; i < 10000; ++i) ((double *)data)[i] = initial(i);
            SOR_execute(100, 100, 1.25, rows, 10);
            checksum += sum((double *)data, 10000);
        }
    } else if (!strcmp(kind, "lu")) {
        double data[64][64], *rows[64];
        int pivot[64];
        for (int r = 0; r < count; ++r) {
            for (int i = 0; i < 64; ++i) {
                rows[i] = data[i];
                for (int j = 0; j < 64; ++j) data[i][j] = initial(i * 64 + j) + (i == j ? 64 : 0);
            }
            if (LU_factor(64, 64, rows, pivot)) return 3;
            checksum += sum((double *)data, 4096);
        }
    } else if (!strcmp(kind, "sparse")) {
        double x[1000], y[1000], val[5000];
        int rows[1001], col[5000];
        for (int i = 0; i < 1000; ++i) { x[i] = initial(i); rows[i] = i * 5; }
        rows[1000] = 5000;
        for (int i = 0; i < 5000; ++i) { val[i] = initial(i); col[i] = (i * 13) % 1000; }
        for (int r = 0; r < count; ++r) {
            SparseCompRow_matmult(1000, y, val, rows, col, x, 10);
            checksum += sum(y, 1000);
        }
    } else if (!strcmp(kind, "montecarlo")) {
        for (int r = 0; r < count; ++r) checksum += MonteCarlo_integrate(65536);
    } else return 2;
    if (!isfinite(checksum) || checksum == 0) return 3;
    printf("CHECK %s %.17g\n", kind, checksum);
    return 0;
}
