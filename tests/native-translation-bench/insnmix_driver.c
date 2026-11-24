// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Instruction-class microbenchmarks: one tight loop per class of work, built
// from the same C for ARM64 (translated) and LoongArch64 (native), so the
// translated/native ratio of each kernel measures that class.
//
// Empty asm statements keep values opaque, so constants are rebuilt and
// branches stay branches. Scalar kernels disable vectorization; the vector
// kernels use generic vector types (NEON on ARM64, LSX on LoongArch64).
//
// Usage: insnmix KERNEL SCALE. Prints "CHECK KERNEL <checksum>".
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

#define NOINLINE __attribute__((noinline))
#define SCALAR _Pragma("clang loop vectorize(disable) interleave(disable)")
#define OPAQUE(x) __asm__ volatile("" : "+r"(x))

typedef float f32x4 __attribute__((vector_size(16)));
typedef int32_t i32x4 __attribute__((vector_size(16)));

// Integer add/sub/xor/shift in four dependency chains.
NOINLINE static uint64_t k_int_alu(long n) {
    uint64_t a = 1, b = 2, c = 3, d = 4;
    SCALAR for (long i = 0; i < n; ++i) {
        a = (a + b) ^ (c >> 3);
        b = (b - c) + (d << 5);
        c = (c ^ a) + (uint64_t)i;
        d = (d + a) - (b >> 7);
    }
    return a ^ b ^ c ^ d;
}

// Multiply and multiply-add.
NOINLINE static uint64_t k_int_mul(long n) {
    uint64_t a = 1, b = 3, c = 5, d = 7;
    SCALAR for (long i = 0; i < n; ++i) {
        a = a * 0x9E3779B1u + b;
        b = b * 0x85EBCA77u + c;
        c = c * 0xC2B2AE3Du + d;
        d = d * 0x27D4EB2Fu + (uint64_t)i;
    }
    return a ^ b ^ c ^ d;
}

// Unsigned and signed division.
NOINLINE static uint64_t k_int_div(long n) {
    uint64_t a = 0xFFFFFFFFFFFFull, s = 0;
    int64_t b = -0x7FFFFFFFFFll;
    SCALAR for (long i = 0; i < n; ++i) {
        uint64_t d = (uint64_t)i | 3;
        s += a / d;
        s ^= (uint64_t)(b / (int64_t)(d + 5));
        a += s & 0xFFFF;
        b -= (int64_t)(s & 0xFF);
    }
    return s ^ a ^ (uint64_t)b;
}

// Bit-field extract/insert, count leading zeros, byte reversal.
NOINLINE static uint64_t k_bitfield(long n) {
    uint64_t a = 0x0123456789ABCDEFull, b = 0xFEDCBA9876543210ull, s = 0;
    SCALAR for (long i = 0; i < n; ++i) {
        uint64_t f = (a >> 13) & 0x3FF;
        b = (b & ~(0x3FFull << 22)) | (f << 22);
        s += (uint64_t)__builtin_clzll(b | 1) + ((a >> 40) & 0xFF);
        a = __builtin_bswap64(a + (uint64_t)i) ^ b;
    }
    return s ^ a ^ b;
}

// Compare and conditional branch; the asm keeps both arms as branches.
NOINLINE static uint64_t k_branch(long n) {
    uint64_t a = 0, b = 0, x = 0x12345;
    SCALAR for (long i = 0; i < n; ++i) {
        x = x * 5 + 1;
        if ((x & 7) < 3) {
            a += x;
            OPAQUE(a);
        } else {
            b ^= x;
            OPAQUE(b);
        }
        if ((int64_t)(a - b) > 0) {
            a -= 3;
            OPAQUE(a);
        }
    }
    return a ^ b ^ x;
}

// Compare and conditional select/increment.
NOINLINE static uint64_t k_select(long n) {
    uint64_t a = 1, b = 2, c = 3, x = 0x777;
    SCALAR for (long i = 0; i < n; ++i) {
        x = x * 5 + 1;
        a = (a > b) ? a - b : b + c;
        c = (x & 1) ? c + a : c - 1;
        b = ((int64_t)(c - a) < 0) ? b + 1 : b ^ x;
    }
    return a ^ b ^ c;
}

// 64-bit constants rebuilt every iteration (MOVZ/MOVK chains on ARM64).
NOINLINE static uint64_t k_constants(long n) {
    uint64_t s = 0;
    SCALAR for (long i = 0; i < n; ++i) {
        uint64_t k1 = 0x123456789ABCDEF0ull, k2 = 0x0FEDCBA987654321ull;
        uint64_t k3 = 0x5555AAAA3333CCCCull, k4 = 0x00FF00FF00FF00FFull;
        OPAQUE(k1);
        OPAQUE(k2);
        OPAQUE(k3);
        OPAQUE(k4);
        s = (s ^ k1) + (k2 ^ (uint64_t)i) + (k3 & s) + k4;
    }
    return s;
}

static uint64_t g_words[4096];
static uint32_t g_index[4096];

// Sequential loads and stores with base+offset addressing.
NOINLINE static uint64_t k_load_store(long n) {
    uint64_t s = 0;
    for (long r = 0; r < n; ++r) {
        SCALAR for (int i = 0; i < 4096; i += 4) {
            uint64_t a = g_words[i], b = g_words[i + 1], c = g_words[i + 2], d = g_words[i + 3];
            s += a ^ b;
            g_words[i] = a + c;
            g_words[i + 2] = c ^ d;
            s ^= d;
        }
        OPAQUE(s);
    }
    return s;
}

// Indexed loads (a[idx[i]]) with scaled register addressing.
NOINLINE static uint64_t k_load_indexed(long n) {
    uint64_t s = 0;
    for (long r = 0; r < n; ++r) {
        SCALAR for (int i = 0; i < 4096; ++i) s += g_words[g_index[i]] ^ (uint64_t)i;
        OPAQUE(s);
    }
    return s;
}

struct pair {
    uint64_t x, y;
};
static struct pair g_pairs[2048];

// Paired loads and stores (LDP/STP on ARM64).
NOINLINE static uint64_t k_load_pair(long n) {
    uint64_t s = 0;
    for (long r = 0; r < n; ++r) {
        SCALAR for (int i = 0; i < 2048; ++i) {
            struct pair p = g_pairs[i];
            p.x += p.y;
            p.y ^= p.x >> 3;
            g_pairs[i] = p;
            s += p.y;
        }
        OPAQUE(s);
    }
    return s;
}

// Scalar double add and multiply in four chains.
NOINLINE static double k_fp_add_mul(long n) {
    double a = 1.0, b = 1.5, c = 0.5, d = 0.25;
    const double k = 0.999999;
    SCALAR for (long i = 0; i < n; ++i) {
        a = a * k + 0.5;
        b = b * k + c;
        c = c * k + 0.25;
        d = (d + a) * 0.5;
    }
    return a + b + c + d;
}

// Fused multiply-add.
NOINLINE static double k_fp_fma(long n) {
    double a = 1.0, b = 1.5, c = 0.5, d = 0.25;
    const double k = 0.999999;
    SCALAR for (long i = 0; i < n; ++i) {
        a = __builtin_fma(a, k, 0.5);
        b = __builtin_fma(b, k, c);
        c = __builtin_fma(c, k, 0.25);
        d = __builtin_fma(d, 0.5, a);
    }
    return a + b + c + d;
}

// Division and square root.
NOINLINE static double k_fp_div_sqrt(long n) {
    double a = 2.0, b = 3.0, s = 0;
    SCALAR for (long i = 0; i < n; ++i) {
        a = __builtin_sqrt(a + 1.0);
        b = 1.0 / (b + 0.5) + 2.0;
        s += a / b;
    }
    return s + a + b;
}

// FP compare, select, maximum and minimum.
NOINLINE static double k_fp_compare(long n) {
    double a = 0.5, b = 0.25, c = 0.75, x = 0.1;
    SCALAR for (long i = 0; i < n; ++i) {
        x = x * 3.9 * (1.0 - x);
        a = __builtin_fmax(a * 0.999, x);
        b = __builtin_fmin(b * 1.001 + 0.001, x);
        c = (x < c) ? c - x * 0.5 : c + x * 0.25;
    }
    return a + b + c + x;
}

// Integer/FP and float/double conversions.
NOINLINE static double k_fp_convert(long n) {
    double x = 1234.5678, s = 0;
    SCALAR for (long i = 0; i < n; ++i) {
        long l = (long)x;
        float f = (float)(x * 0.5);
        int32_t w = (int32_t)f;
        x = (double)(l ^ (i & 255)) * 0.75 + (double)w * 0.25 + (double)f;
        s += (double)(uint32_t)w;
        if (x > 1e6) x *= 1e-3;
    }
    return s + x;
}

// Generic 128-bit float vectors.
NOINLINE static double k_vec_float(long n) {
    f32x4 a = {1, 2, 3, 4}, b = {0.5f, 0.25f, 0.125f, 1}, c = {0.1f, 0.2f, 0.3f, 0.4f};
    f32x4 d = {4, 3, 2, 1};
    const f32x4 k = {0.5f, 0.55f, 0.6f, 0.65f};
    for (long i = 0; i < n; ++i) {
        a = a * k + b * 0.25f;
        b = b * k + c * 0.25f;
        c = c * k + d * 0.25f;
        d = d * k + a * 0.25f + 0.125f;
    }
    f32x4 s = a + b + c + d;
    return (double)s[0] + s[1] + s[2] + s[3];
}

// Generic 128-bit integer vectors: add, xor, shift, compare.
NOINLINE static uint64_t k_vec_int(long n) {
    i32x4 a = {1, 2, 3, 4}, b = {5, 6, 7, 8}, c = {9, 10, 11, 12};
    for (long i = 0; i < n; ++i) {
        a = (a + b) ^ (c >> 3);
        b = (b - c) + (a << 2);
        c = c ^ (a > b);
    }
    i32x4 s = a ^ b ^ c;
    return (uint32_t)s[0] ^ ((uint64_t)(uint32_t)s[1] << 8) ^ (uint32_t)s[2] ^ (uint32_t)s[3];
}

// Atomic add and compare-and-swap (exclusive load/store loops on ARMv8.0).
NOINLINE static uint64_t k_atomic(long n) {
    static uint64_t counter, word;
    uint64_t s = 0;
    counter = 0;
    word = 0;
    for (long i = 0; i < n; ++i) {
        s += __atomic_fetch_add(&counter, (uint64_t)i, __ATOMIC_SEQ_CST);
        uint64_t expected = __atomic_load_n(&word, __ATOMIC_RELAXED);
        while (!__atomic_compare_exchange_n(&word, &expected, expected + s, 0, __ATOMIC_ACQ_REL,
                                            __ATOMIC_RELAXED)) {
        }
    }
    return s ^ counter ^ word;
}

NOINLINE static uint64_t leaf(uint64_t a, uint64_t b) {
    OPAQUE(a);
    return a * 3 + b;
}

// Direct calls to a leaf function (BL/RET).
NOINLINE static uint64_t k_call(long n) {
    uint64_t s = 1;
    for (long i = 0; i < n; ++i) s = leaf(s, (uint64_t)i);
    return s;
}

NOINLINE static uint64_t fib(uint64_t n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }

// Recursive calls with stack frames.
NOINLINE static uint64_t k_call_recursive(long n) {
    uint64_t s = 0;
    for (long i = 0; i < n; ++i) {
        uint64_t depth = 20;
        OPAQUE(depth);
        s += fib(depth);
    }
    return s;
}

NOINLINE static uint64_t op0(uint64_t x) { return x + 1; }
NOINLINE static uint64_t op1(uint64_t x) { return x ^ 0x55; }
NOINLINE static uint64_t op2(uint64_t x) { return x * 3; }
NOINLINE static uint64_t op3(uint64_t x) { return x - 7; }
static uint64_t (*const g_ops[4])(uint64_t) = {op0, op1, op2, op3};

// Indirect calls through a function-pointer table (BLR).
NOINLINE static uint64_t k_call_indirect(long n) {
    uint64_t s = 1;
    for (long i = 0; i < n; ++i) {
        uint64_t (*f)(uint64_t) = g_ops[(s ^ (uint64_t)i) & 3];
        OPAQUE(f);
        s = f(s);
    }
    return s;
}

// A dense switch: jump-table indirect branch (BR). Sixteen arms, each with
// its own barrier, so the compiler keeps a table instead of a compare tree.
#define ARM(n, expr) \
    case n:          \
        s = expr;    \
        OPAQUE(s);   \
        break;
NOINLINE static uint64_t k_switch(long n) {
    uint64_t s = 1, x = 0x9876;
    for (long i = 0; i < n; ++i) {
        x = x * 5 + 1;
        switch ((x >> 7) & 15) {
            ARM(0, s + x)
            ARM(1, s ^ (x << 1))
            ARM(2, s - (x >> 2))
            ARM(3, s * 3 + 1)
            ARM(4, s ^ 0x1234)
            ARM(5, s + (uint64_t)i)
            ARM(6, (s >> 1) | (s << 63))
            ARM(7, s - 5)
            ARM(8, s + 77)
            ARM(9, s ^ (x >> 3))
            ARM(10, s * 5)
            ARM(11, s - x)
            ARM(12, s | 0x100)
            ARM(13, s & ~(uint64_t)0x100)
            ARM(14, s + (x << 2))
            default:
                s ^= 0xFFFF;
                OPAQUE(s);
                break;
        }
    }
    return s;
}
#undef ARM

// Small memcpy calls into the (translated) C library.
NOINLINE static uint64_t k_libc_memcpy(long n) {
    static unsigned char src[64], dst[64];
    uint64_t s = 0;
    for (int i = 0; i < 64; ++i) src[i] = (unsigned char)(i * 7);
    for (long i = 0; i < n; ++i) {
        src[i & 63] = (unsigned char)i;
        memcpy(dst, src, 32 + (i & 31));
        s += dst[i & 31];
    }
    return s;
}

// Math library calls.
NOINLINE static double k_libm(long n) {
    double s = 0, x = 0.1;
    for (long i = 0; i < n; ++i) {
        s += sin(x) + exp(-x);
        x += 0.001;
        if (x > 3) x -= 3;
    }
    return s;
}

// System calls (SVC into the kernel).
NOINLINE static uint64_t k_syscall(long n) {
    uint64_t s = 0;
    for (long i = 0; i < n; ++i) s += (uint64_t)syscall(SYS_getppid);
    return s;
}

struct kernel {
    const char *name;
    long iterations;  // At scale 1.
    int fp;
    uint64_t (*run)(long);
    double (*run_fp)(long);
};

static const struct kernel g_kernels[] = {
    {"int_alu", 100000000, 0, k_int_alu, NULL},
    {"int_mul", 50000000, 0, k_int_mul, NULL},
    {"int_div", 10000000, 0, k_int_div, NULL},
    {"bitfield", 50000000, 0, k_bitfield, NULL},
    {"branch", 50000000, 0, k_branch, NULL},
    {"select", 50000000, 0, k_select, NULL},
    {"constants", 50000000, 0, k_constants, NULL},
    {"load_store", 20000, 0, k_load_store, NULL},
    {"load_indexed", 20000, 0, k_load_indexed, NULL},
    {"load_pair", 30000, 0, k_load_pair, NULL},
    {"fp_add_mul", 50000000, 1, NULL, k_fp_add_mul},
    {"fp_fma", 50000000, 1, NULL, k_fp_fma},
    {"fp_div_sqrt", 10000000, 1, NULL, k_fp_div_sqrt},
    {"fp_compare", 30000000, 1, NULL, k_fp_compare},
    {"fp_convert", 30000000, 1, NULL, k_fp_convert},
    {"vec_float", 50000000, 1, NULL, k_vec_float},
    {"vec_int", 50000000, 0, k_vec_int, NULL},
    {"atomic", 10000000, 0, k_atomic, NULL},
    {"call", 50000000, 0, k_call, NULL},
    {"call_recursive", 2000, 0, k_call_recursive, NULL},
    {"call_indirect", 30000000, 0, k_call_indirect, NULL},
    {"switch", 30000000, 0, k_switch, NULL},
    {"libc_memcpy", 10000000, 0, k_libc_memcpy, NULL},
    {"libm", 5000000, 1, NULL, k_libm},
    {"syscall", 1000000, 0, k_syscall, NULL},
};

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    double scale = atof(argv[2]);
    if (!(scale > 0 && scale <= 100)) return 2;
    for (int i = 0; i < 4096; ++i) {
        g_words[i] = (uint64_t)i * 0x9E3779B97F4A7C15ull;
        g_index[i] = (uint32_t)((i * 2654435761u) & 4095);
    }
    for (int i = 0; i < 2048; ++i) g_pairs[i] = (struct pair){(uint64_t)i, (uint64_t)i * 3};
    for (size_t k = 0; k < sizeof(g_kernels) / sizeof(g_kernels[0]); ++k) {
        const struct kernel *kernel = &g_kernels[k];
        if (strcmp(argv[1], kernel->name)) continue;
        long n = (long)(kernel->iterations * scale);
        if (kernel->fp) {
            double r = kernel->run_fp(n);
            if (!isfinite(r)) return 3;
            printf("CHECK %s %.17g\n", kernel->name, r);
        } else {
            printf("CHECK %s %llu\n", kernel->name, (unsigned long long)kernel->run(n));
        }
        return 0;
    }
    return 2;
}
