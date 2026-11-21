#!/usr/bin/env python3
"""Writes p13work.c: 300 functions called through a table often enough to be
translated, and 100 that are never called. A profile-selected AOT artifact of
the program must contain the first and not the second."""
import sys

called, unused = 300, 100
lines = ["#include <stdio.h>", "#include <stdlib.h>", ""]
for prefix, count in (("f", called), ("g", unused)):
    for i in range(count):
        lines += [f"__attribute__((noinline)) unsigned long {prefix}{i}(unsigned long x) {{",
                  f"  if (x & {1 << (i % 7)}) x = x * {2 * i + 3} + {i};",
                  f"  else x ^= x >> {1 + i % 13};",
                  f"  return x + {i * 7919 % 1000};",
                  "}"]
lines += ["", "typedef unsigned long (*Function)(unsigned long);",
          "Function g_called[] = {" + ", ".join(f"f{i}" for i in range(called)) + "};",
          "Function g_unused[] = {" + ", ".join(f"g{i}" for i in range(unused)) + "};",
          "",
          "int main(int argc, char** argv) {",
          "  const int rounds = argc > 1 ? atoi(argv[1]) : 20;",
          "  unsigned long sum = 0;",
          "  for (int r = 0; r < rounds; ++r)",
          f"    for (int i = 0; i < {called}; ++i) sum = g_called[i](sum + r);",
          "  if (argc > 2) sum += g_unused[atoi(argv[2]) % " + str(unused) + "](sum);",
          '  printf("%lu\\n", sum);',
          "  return 0;",
          "}"]
open(sys.argv[1], "w").write("\n".join(lines) + "\n")
