// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// A real dispatcher exercise: unsupported FRINTX followed by supported integer
// instructions. Exit status checks the interpreted result and iteration count.
.text
.global _start
_start:
    mov x20, #10000
    mov x21, #0
    fmov d0, #1.5
1:
    frintx d1, d0
    add x21, x21, #1
    subs x20, x20, #1
    b.ne 1b
    fcvtzs x0, d1
    cmp x0, #2
    cset w0, ne
    mov x22, #10000
    cmp x21, x22
    cset w1, ne
    orr w0, w0, w1
    mov x8, #93
    svc #0
