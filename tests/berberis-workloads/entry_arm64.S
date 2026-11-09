// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
.text
.global _start
.type _start, %function
_start:
    ldr x0, [sp]
    add x1, sp, #8
    bl workload_main
    mov x8, #93
    svc #0
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
