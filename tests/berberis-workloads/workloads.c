// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Freestanding ARM64 workloads, also compiled natively for a reference run.
// No app assets, network, libc algorithm substitution, or fixed runtime
// address.
#include <stddef.h>
#include <stdint.h>
#ifdef WORKLOAD_NATIVE_REFERENCE
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#else
static long sys_call(long number, long a, long b, long c) {
  register long x8 __asm__("x8") = number;
  register long x0 __asm__("x0") = a;
  register long x1 __asm__("x1") = b;
  register long x2 __asm__("x2") = c;
  __asm__ volatile("svc #0"
                   : "+r"(x0)
                   : "r"(x8), "r"(x1), "r"(x2)
                   : "memory", "cc");
  return x0;
}
#endif

static uint64_t now(void) {
#ifdef WORKLOAD_NATIVE_REFERENCE
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
#else
  struct {
    long tv_sec, tv_nsec;
  } t;
  if (sys_call(113, 1, (long)&t, 0)) return 0;
#endif
  return (uint64_t)t.tv_sec * 1000000000ULL + t.tv_nsec;
}
static void print(const char* s) {
  size_t size = 0;
  while (s[size]) ++size;
  while (size) {
#ifdef WORKLOAD_NATIVE_REFERENCE
    long written = write(1, s, size);
#else
    long written = sys_call(64, 1, (long)s, size);
#endif
    if (written <= 0) return;
    s += written;
    size -= written;
  }
}
static void number(uint64_t n) {
  char text[24];
  unsigned i = sizeof(text) - 1;
  text[i] = 0;
  do {
    text[--i] = '0' + n % 10;
    n /= 10;
  } while (n);
  print(text + i);
}
static uint32_t parse_argument(const char* s) {
  uint32_t result = 0;
  while (*s >= '0' && *s <= '9') result = result * 10 + *s++ - '0';
  return result;
}

static uint8_t bytes[2048];
static uint8_t decoded[2048];
static uint32_t links[256];
static uint32_t vectors[256] __attribute__((aligned(16)));
static float floats[256];
static const char decimal[] = "12345,6789,42,987654,0,314159,271828,65535,";
#define KERNEL __attribute__((noinline))

static KERNEL uint64_t decimal_parse(void) {
  uint64_t sum = 0;
  for (unsigned repeat = 0; repeat < 32; ++repeat) {
    uint32_t n = 0;
    for (const char* p = decimal; *p; ++p) {
      if (*p == ',') {
        sum += n;
        n = 0;
      } else
        n = n * 10 + *p - '0';
    }
  }
  return sum;
}
static KERNEL uint64_t hash_bytes(void) {
  uint32_t hash = 2166136261u;
  for (unsigned i = 0; i < sizeof(bytes); ++i)
    hash = (hash ^ bytes[i]) * 16777619u;
  return hash;
}
static KERNEL uint64_t rle_expand(void) {
  unsigned out = 0;
  for (unsigned i = 0; i < 256; ++i) {
    unsigned count = (bytes[2 * i] & 7) + 1;
    uint8_t value = bytes[2 * i + 1];
    while (count--) decoded[out++] = value;
  }
  uint64_t sum = 0;
  for (unsigned i = 0; i < out; ++i) sum += (i + 1) * decoded[i];
  return sum;
}
static KERNEL uint64_t pointer_chase(void) {
  uint32_t index = 0;
  uint64_t sum = 0;
  for (unsigned i = 0; i < 4096; ++i) {
    index = links[index];
    sum += index;
  }
  return sum;
}
typedef uint32_t V4 __attribute__((vector_size(16)));
static KERNEL uint64_t vector_mix(void) {
  V4 sum = {1, 2, 3, 4};
  const V4* input = (const V4*)vectors;
  for (unsigned repeat = 0; repeat < 16; ++repeat) {
    for (unsigned i = 0; i < 64; ++i) {
      sum = (sum + input[i]) ^ (input[i] >> 3);
      sum = (sum << 1) | (sum >> 31);
    }
  }
  return (uint64_t)sum[0] + sum[1] + sum[2] + sum[3];
}
static KERNEL uint64_t float_dot(void) {
  float sum = 0;
  for (unsigned repeat = 0; repeat < 16; ++repeat)
    for (unsigned i = 0; i < 256; ++i) sum += floats[i] * floats[255 - i];
  return (uint64_t)sum;
}
static KERNEL uint32_t add7(uint32_t x) { return x + 7; }
static KERNEL uint32_t mix(uint32_t x) { return (x << 3) ^ (x >> 5); }
static KERNEL uint32_t affine(uint32_t x) { return x * 33 + 1; }
static KERNEL uint32_t mask(uint32_t x) { return x ^ 0x5a5a5a5a; }
static uint32_t (*volatile dispatch[])(uint32_t) = {add7, mix, affine, mask};
static KERNEL uint64_t indirect_calls(void) {
  uint32_t value = 1;
  for (unsigned i = 0; i < 1024; ++i) value = dispatch[bytes[i] & 3](value);
  return value;
}
static uint32_t atomic_value;
static KERNEL uint64_t atomic_update(void) {
  __atomic_store_n(&atomic_value, 0, __ATOMIC_RELAXED);
  uint64_t sum = 0;
  for (unsigned i = 0; i < 512; ++i)
    sum += __atomic_fetch_add(&atomic_value, i & 7, __ATOMIC_SEQ_CST);
  return sum ^ __atomic_load_n(&atomic_value, __ATOMIC_SEQ_CST);
}

static const struct {
  const char* name;
  uint64_t (*run)(void);
} kernels[] = {
    {"decimal_parse", decimal_parse},   {"hash_bytes", hash_bytes},
    {"rle_expand", rle_expand},         {"pointer_chase", pointer_chase},
    {"vector_mix", vector_mix},         {"float_dot", float_dot},
    {"indirect_calls", indirect_calls}, {"atomic_update", atomic_update},
};
static volatile uint64_t sink;
int workload_main(long argc, char** argv) {
  if (argc != 3) return 2;
  unsigned index = parse_argument(argv[1]),
           iterations = parse_argument(argv[2]);
  if (index >= sizeof(kernels) / sizeof(kernels[0]) || !iterations ||
      iterations > 1000000)
    return 2;
  for (unsigned i = 0; i < sizeof(bytes); ++i) bytes[i] = (i * 73 + 19) & 255;
  for (unsigned i = 0; i < 256; ++i) {
    links[i] = (i * 5 + 1) & 255;
    vectors[i] = i * 2654435761u + 17;
    floats[i] = (float)(i & 15) * 0.5f;
  }
  uint64_t start = now(), result = kernels[index].run(),
           first_ns = now() - start;
  uint64_t errors = 0;
  uint64_t warmup_start = now();
  for (unsigned i = 0; i < 1100; ++i) {
    uint64_t check = kernels[index].run();
    errors += check != result;
    sink = check;
  }
  uint64_t warmup_ns = now() - warmup_start;
  start = now();
  for (unsigned i = 0; i < iterations; ++i) {
    uint64_t check = kernels[index].run();
    errors += check != result;
    sink = check;
  }
  uint64_t elapsed = now() - start;
  uint64_t cpu_us = 0, maxrss_kb = 0;
#ifdef WORKLOAD_NATIVE_REFERENCE
  struct rusage usage;
  if (getrusage(RUSAGE_SELF, &usage)) return 3;
  cpu_us = (uint64_t)(usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000000 +
           usage.ru_utime.tv_usec + usage.ru_stime.tv_usec;
  maxrss_kb = usage.ru_maxrss;
#else
  // ARM64 Linux rusage: two timevals followed by fourteen signed long fields.
  long usage[18] = {0};
  if (sys_call(165, 0, (long)usage, 0)) return 3;
  cpu_us = (uint64_t)(usage[0] + usage[2]) * 1000000 + usage[1] + usage[3];
  maxrss_kb = usage[4];
#endif
  print("{\"workload\":\"");
  print(kernels[index].name);
  print("\",\"iterations\":");
  number(iterations);
  print(",\"checksum\":");
  number(result);
  print(",\"errors\":");
  number(errors);
  print(",\"first_ns\":");
  number(first_ns);
  print(",\"warmup_ns\":");
  number(warmup_ns);
  print(",\"elapsed_ns\":");
  number(elapsed);
  print(",\"cpu_us\":");
  number(cpu_us);
  print(",\"maxrss_kb\":");
  number(maxrss_kb);
  print("}\n");
  return errors ? 1 : 0;
}
#ifdef WORKLOAD_NATIVE_REFERENCE
int main(int argc, char** argv) { return workload_main(argc, argv); }
#endif
