.text
.global _start
_start:
  msr fpcr, xzr
  mov x19, #10000
1:
  msr fpsr, xzr
  movz w1, #0
  movk w1, #0x3f80, lsl #16
  dup v1.4s, w1
  dup v2.4s, w1
  dup v0.4s, w1
  bl first_fma
  bl second_fma
  umov w3, v0.s[0]
  movz w4, #0x4040, lsl #16
  cmp w3, w4
  b.ne 4f
  mrs x6, fpsr
  cbnz x6, 5f
  movz w1, #1
  movk w1, #0x7f80, lsl #16
  dup v1.4s, w1
  dup v0.4s, wzr
  bl first_fma
  bl second_fma
  umov w3, v0.s[0]
  movz w4, #1
  movk w4, #0x7fc0, lsl #16
  cmp w3, w4
  b.ne 6f
  mrs x6, fpsr
  cmp x6, #1
  b.ne 7f
  subs x19, x19, #1
  b.ne 1b
  mov x0, #0
  b 3f
4:
  mov x0, #2
  b 3f
5:
  mov x0, #3
  b 3f
6:
  mov x0, #4
  b 3f
7:
  mov x0, #5
3:
  mov x8, #93
  svc #0
  brk #0

.p2align 4
first_fma:
  fmla v0.4s, v1.4s, v2.4s
  ret
.p2align 4
second_fma:
  fmla v0.4s, v1.4s, v2.4s
  ret
