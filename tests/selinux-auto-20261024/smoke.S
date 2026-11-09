.text
.global _start
.type _start,%function
_start:
  mov x0,#0
  bl outer
  cmp x0,#42
  b.ne fail
  mov x0,#1
  adr x1,message
  mov x2,#6
  mov x8,#64
  svc #0
  mov x0,#0
  mov x8,#93
  svc #0
fail:
  mov x0,#99
  mov x8,#93
  svc #0
.size _start,.-_start
.type outer,%function
outer:
  stp x29,x30,[sp,#-16]!
  bl inner
  ldp x29,x30,[sp],#16
  ret
.size outer,.-outer
.type inner,%function
inner:
  add x0,x0,#42
  ret
.size inner,.-inner
message: .ascii "AOTOK\n"
