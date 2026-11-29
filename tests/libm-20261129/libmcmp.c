// Bit-for-bit comparison of libm results between the guest (aarch64, run
// translated) and the host (loongarch64, native) libraries.
//
//   libmcmp gen F     writes, for every input of F's fixed input set, the
//                     input bits and the result bits to stdout (guest side).
//   libmcmp cmp F     reads that stream from stdin, checks that the inputs
//                     are the same, computes F natively and compares.
//   libmcmp list      prints the function names.
//   libmcmp errno     prints errno after a few overflow and domain errors.
//
// Inputs come from integer arithmetic and exact conversions only, and the
// program is built with -ffp-contract=off, so both builds generate the same
// inputs; cmp verifies that. Results are equal when their bits are equal or
// when both are NaN (payloads and NaN signs are not compared). The guest
// expf/powf symbols are proxy stubs that already call the host, so the
// aarch64 build calls the guest implementations under __expf_finite and
// __powf_finite. With LIBMCMP_PLAIN set it calls expf and powf themselves,
// to check the stubs' path.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum Kind { D1, D2, DSC, F1, F2, FSC };

struct Function {
    const char* name;
    enum Kind kind;
    void* host;           // address in libm, resolved at startup
    const char* guest;    // symbol the aarch64 build calls instead, or NULL
};

#define FN(name, kind) {#name, kind, NULL, NULL}
static struct Function functions[] = {
    FN(sin, D1), FN(cos, D1), FN(tan, D1), FN(asin, D1), FN(acos, D1), FN(atan, D1),
    FN(sinh, D1), FN(cosh, D1), FN(tanh, D1), FN(exp, D1), FN(exp2, D1), FN(expm1, D1),
    FN(log, D1), FN(log2, D1), FN(log10, D1), FN(log1p, D1), FN(cbrt, D1),
    // FRINTA in the arm64 builds (bionic's __builtin_round).
    FN(round, D1), FN(roundf, F1),
    FN(atan2, D2), FN(pow, D2), FN(hypot, D2), FN(fmod, D2), FN(sincos, DSC),
    FN(sinf, F1), FN(cosf, F1), FN(tanf, F1), FN(asinf, F1), FN(acosf, F1), FN(atanf, F1),
    FN(sinhf, F1), FN(coshf, F1), FN(tanhf, F1), {"expf", F1, NULL, "__expf_finite"},
    FN(exp2f, F1), FN(expm1f, F1), FN(logf, F1), FN(log2f, F1), FN(log10f, F1),
    FN(log1pf, F1), FN(cbrtf, F1),
    FN(atan2f, F2), {"powf", F2, NULL, "__powf_finite"}, FN(hypotf, F2), FN(fmodf, F2),
    FN(sincosf, FSC),
};
#define COUNT (sizeof(functions) / sizeof(functions[0]))

static uint64_t state;
static uint64_t Next(void) {  // splitmix64
    uint64_t z = (state += 0x9e3779b97f4a7c15ull);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ull;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebull;
    return z ^ (z >> 31);
}
static double Unit(void) { return (double)(Next() >> 11) * 0x1p-53; }  // [0, 1), exact
static double Uniform(double lo, double hi) {
    // lo + (hi - lo) * u with hi - lo a power of two times an integer: the
    // product is exact for the ranges used below; the sum rounds the same way
    // on both builds (no contraction).
    return lo + (hi - lo) * Unit();
}
static double Bits64(uint64_t b) { double d; memcpy(&d, &b, 8); return d; }
static float Bits32(uint32_t b) { float f; memcpy(&f, &b, 4); return f; }
static uint64_t Of64(double d) { uint64_t b; memcpy(&b, &d, 8); return b; }
static uint32_t Of32(float f) { uint32_t b; memcpy(&b, &f, 4); return b; }

static const double kSpecials[] = {
    0.0, -0.0, INFINITY, -INFINITY, NAN, 1.0, -1.0, 0.5, -0.5, 2.0, -2.0, 0x1p-1074, -0x1p-1074,
    0x1p-1022, -0x1p-1022, 0x1.fffffffffffffp+1023, -0x1.fffffffffffffp+1023, 0x1p-30, 3.0, 10.0,
    0.1, 1e-300, 1e300, 709.782712893384, -745.1332191019411, 88.72283905206835, -103.97207708,
    1.5707963267948966, 3.141592653589793, 6.283185307179586, 1e22, 1e100, 0x1p+1023, 0.75,
    0.9999999999999999, 1.0000000000000002, 100.0, -100.0, 1024.0, -1075.0,
};
#define NSPECIALS (sizeof(kSpecials) / sizeof(kSpecials[0]))

// Input i of a unary double function; returns 0 past the end.
static int DoubleInput(long i, double* x) {
    const long block = 1L << 20;
    if (i < block) { *x = Bits64(Next()); return 1; }
    if (i < 2 * block) { *x = Uniform(-1, 1); return 1; }
    if (i < 3 * block) { *x = Uniform(-32, 32); return 1; }
    if (i < 4 * block) {  // |x| in 2^[-64, 64), both signs
        double m = ldexp(1.0 + Unit(), (int)(Next() % 128) - 64);
        *x = (Next() & 1) ? -m : m;
        return 1;
    }
    if (i < 4 * block + block / 4) {  // huge: 2^[64, 1024)
        double m = ldexp(1.0 + Unit(), 64 + (int)(Next() % 960));
        if (isinf(m)) m = 0x1.fffffffffffffp+1023;
        *x = (Next() & 1) ? -m : m;
        return 1;
    }
    i -= 4 * block + block / 4;
    if (i < (long)NSPECIALS) { *x = kSpecials[i]; return 1; }
    return 0;
}
static int FloatInput(long i, float* x) {
    const long block = 1L << 20;
    if (i < 16 * block) { *x = Bits32((uint32_t)i * 0x9e3779b1u); return 1; }  // spread over all floats
    if (i < 17 * block) { *x = (float)Uniform(-1, 1); return 1; }
    if (i < 18 * block) { *x = (float)Uniform(-32, 32); return 1; }
    if (i < 19 * block) { *x = (float)Uniform(-1024, 1024); return 1; }
    i -= 19 * block;
    if (i < (long)NSPECIALS) { *x = (float)kSpecials[i]; return 1; }
    return 0;
}
static int DoublePair(long i, double* x, double* y) {
    const long block = 1L << 20;
    if (i < block) { *x = Bits64(Next()); *y = Bits64(Next()); return 1; }
    if (i < 2 * block) { *x = Uniform(0, 16); *y = Uniform(-16, 16); return 1; }
    if (i < 3 * block) { *x = Uniform(-128, 128); *y = Uniform(-128, 128); return 1; }
    if (i < 3 * block + block / 2) {  // integer exponents
        *x = Uniform(-16, 16);
        *y = (double)((int)(Next() % 65) - 32);
        return 1;
    }
    i -= 3 * block + block / 2;
    if (i < (long)(NSPECIALS * NSPECIALS)) {
        *x = kSpecials[i / NSPECIALS];
        *y = kSpecials[i % NSPECIALS];
        return 1;
    }
    return 0;
}
static int FloatPair(long i, float* x, float* y) {
    const long block = 1L << 20;
    if (i < 2 * block) { *x = Bits32((uint32_t)Next()); *y = Bits32((uint32_t)Next()); return 1; }
    if (i < 3 * block) { *x = (float)Uniform(0, 16); *y = (float)Uniform(-16, 16); return 1; }
    if (i < 4 * block) { *x = (float)Uniform(-128, 128); *y = (float)Uniform(-128, 128); return 1; }
    if (i < 4 * block + block / 2) {
        *x = (float)Uniform(-16, 16);
        *y = (float)((int)(Next() % 65) - 32);
        return 1;
    }
    i -= 4 * block + block / 2;
    if (i < (long)(NSPECIALS * NSPECIALS)) {
        *x = (float)kSpecials[i / NSPECIALS];
        *y = (float)kSpecials[i % NSPECIALS];
        return 1;
    }
    return 0;
}

// One record: up to two inputs and two results, as raw bits.
struct Record { uint64_t in[2], out[2]; };

static int Produce(const struct Function* f, long i, struct Record* r) {
    memset(r, 0, sizeof(*r));
    double x, y, s, c;
    float fx, fy, fs, fc;
    switch (f->kind) {
        case D1:
            if (!DoubleInput(i, &x)) return 0;
            r->in[0] = Of64(x);
            r->out[0] = Of64(((double (*)(double))f->host)(x));
            return 1;
        case D2:
            if (!DoublePair(i, &x, &y)) return 0;
            r->in[0] = Of64(x), r->in[1] = Of64(y);
            r->out[0] = Of64(((double (*)(double, double))f->host)(x, y));
            return 1;
        case DSC:
            if (!DoubleInput(i, &x)) return 0;
            ((void (*)(double, double*, double*))f->host)(x, &s, &c);
            r->in[0] = Of64(x), r->out[0] = Of64(s), r->out[1] = Of64(c);
            return 1;
        case F1:
            if (!FloatInput(i, &fx)) return 0;
            r->in[0] = Of32(fx);
            r->out[0] = Of32(((float (*)(float))f->host)(fx));
            return 1;
        case F2:
            if (!FloatPair(i, &fx, &fy)) return 0;
            r->in[0] = Of32(fx), r->in[1] = Of32(fy);
            r->out[0] = Of32(((float (*)(float, float))f->host)(fx, fy));
            return 1;
        case FSC:
            if (!FloatInput(i, &fx)) return 0;
            ((void (*)(float, float*, float*))f->host)(fx, &fs, &fc);
            r->in[0] = Of32(fx), r->out[0] = Of32(fs), r->out[1] = Of32(fc);
            return 1;
    }
    return 0;
}

static int Wide(const struct Function* f) { return f->kind == D1 || f->kind == D2 || f->kind == DSC; }
static int IsNan(const struct Function* f, uint64_t b) {
    return Wide(f) ? isnan(Bits64(b)) : isnan(Bits32((uint32_t)b));
}
// Distance in units in the last place, through the sign-magnitude order.
static uint64_t Ulps(const struct Function* f, uint64_t a, uint64_t b) {
    const uint64_t sign = Wide(f) ? 1ull << 63 : 1ull << 31;
    int64_t oa = (a & sign) ? -(int64_t)(a & (sign - 1)) : (int64_t)a;
    int64_t ob = (b & sign) ? -(int64_t)(b & (sign - 1)) : (int64_t)b;
    return oa > ob ? (uint64_t)(oa - ob) : (uint64_t)(ob - oa);
}

static struct Function* Find(const char* name) {
    for (size_t i = 0; i < COUNT; ++i)
        if (!strcmp(functions[i].name, name)) return &functions[i];
    return NULL;
}

static void Resolve(void) {
    for (size_t i = 0; i < COUNT; ++i) {
        struct Function* f = &functions[i];
        const char* symbol = f->name;
#if defined(__aarch64__)
        if (f->guest && !getenv("LIBMCMP_PLAIN")) symbol = f->guest;
#endif
        f->host = dlsym(RTLD_DEFAULT, symbol);
        if (!f->host) {
            fprintf(stderr, "missing %s\n", symbol);
            exit(2);
        }
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "list")) {
        for (size_t i = 0; i < COUNT; ++i) printf("%s\n", functions[i].name);
        return 0;
    }
    Resolve();
    if (!strcmp(argv[1], "errno")) {
        volatile double big = 1000, neg = -1, zero = 0, half = 0.5;
        volatile float fbig = 1000;
        double (*vexp)(double) = (double (*)(double))Find("exp")->host;
        double (*vlog)(double) = (double (*)(double))Find("log")->host;
        double (*vpow)(double, double) = (double (*)(double, double))Find("pow")->host;
        float (*vexpf)(float) = (float (*)(float))Find("expf")->host;
        errno = 0; vexp(big); printf("exp(1000) errno=%d\n", errno);
        errno = 0; vlog(neg); printf("log(-1) errno=%d\n", errno);
        errno = 0; vlog(zero); printf("log(0) errno=%d\n", errno);
        errno = 0; vpow(neg, half); printf("pow(-1,0.5) errno=%d\n", errno);
        errno = 0; vexpf(fbig); printf("expf(1000) errno=%d\n", errno);
        return 0;
    }
    if (argc < 3) return 2;
    struct Function* f = Find(argv[2]);
    if (!f) return 2;
    state = 0x5eed0000u + (uint64_t)(f - functions);
    struct Record r;
    if (!strcmp(argv[1], "gen")) {
        static struct Record buffer[4096];
        size_t n = 0;
        for (long i = 0; Produce(f, i, &r); ++i) {
            buffer[n++] = r;
            if (n == 4096) {
                if (fwrite(buffer, sizeof(r), n, stdout) != n) return 3;
                n = 0;
            }
        }
        if (n && fwrite(buffer, sizeof(r), n, stdout) != n) return 3;
        return 0;
    }
    if (strcmp(argv[1], "cmp")) return 2;
    // Guest results are hashed after mapping NaNs to one value, so two guest
    // runs (for example with different translator switches) can be compared.
    uint64_t hash = 0xcbf29ce484222325ull;
    long total = 0, nan_both = 0, nan_one = 0, zero_sign = 0, inputs_differ = 0;
    long by_ulps[4] = {0};  // 1, 2, 3-16, more
    uint64_t worst = 0;
    int shown = 0;
    struct Record g;
    for (long i = 0; Produce(f, i, &r); ++i, ++total) {
        if (fread(&g, sizeof(g), 1, stdin) != 1) {
            printf("%s: guest stream ended at %ld\n", f->name, i);
            return 4;
        }
        if (g.in[0] != r.in[0] || g.in[1] != r.in[1]) {
            if (inputs_differ++ < 3)
                printf("%s: input %ld differs: %016llx %016llx / %016llx %016llx\n", f->name, i,
                       (unsigned long long)g.in[0], (unsigned long long)g.in[1],
                       (unsigned long long)r.in[0], (unsigned long long)r.in[1]);
            continue;
        }
        const int outputs = (f->kind == DSC || f->kind == FSC) ? 2 : 1;
        for (int k = 0; k < outputs; ++k) {
            uint64_t a = g.out[k], b = r.out[k];
            uint64_t canon = IsNan(f, a) ? 0x7ff8000000000000ull : a;
            hash = (hash ^ canon) * 0x100000001b3ull;
            if (a == b) continue;
            const int na = IsNan(f, a), nb = IsNan(f, b);
            if (na && nb) { ++nan_both; continue; }
            const char* what;
            if (na != nb) {
                ++nan_one;
                what = "nan";
            } else {
                uint64_t u = Ulps(f, a, b);
                if (u == 0) {
                    ++zero_sign;
                    what = "zero sign";
                } else {
                    ++by_ulps[u == 1 ? 0 : u == 2 ? 1 : u <= 16 ? 2 : 3];
                    if (u > worst) worst = u;
                    what = "ulps";
                }
            }
            if (shown++ < 6) {
                if (Wide(f))
                    printf("  %s %s%s in %a %a: guest %a host %a\n", f->name, what,
                           k ? " (cos)" : "", Bits64(r.in[0]), Bits64(r.in[1]), Bits64(a),
                           Bits64(b));
                else
                    printf("  %s %s%s in %a %a: guest %a host %a\n", f->name, what,
                           k ? " (cos)" : "", Bits32((uint32_t)r.in[0]),
                           Bits32((uint32_t)r.in[1]), Bits32((uint32_t)a), Bits32((uint32_t)b));
            }
        }
    }
    if (fread(&g, sizeof(g), 1, stdin) == 1) printf("%s: guest stream is longer\n", f->name);
    const long differ = nan_one + zero_sign + by_ulps[0] + by_ulps[1] + by_ulps[2] + by_ulps[3];
    printf("%s: %ld inputs, %ld differ (1 ulp %ld, 2 ulp %ld, 3-16 ulp %ld, more %ld, max %llu; "
           "nan/non-nan %ld, zero sign %ld; both nan, other bits %ld; inputs differ %ld) "
           "guest hash %016llx\n",
           f->name, total, differ, by_ulps[0], by_ulps[1], by_ulps[2], by_ulps[3],
           (unsigned long long)worst, nan_one, zero_sign, nan_both, inputs_differ,
           (unsigned long long)hash);
    return 0;
}
