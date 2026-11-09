.text
.global spawn_thread
.type spawn_thread,%function
spawn_thread:
    mov x2,xzr
    mov x3,xzr
    mov x4,xzr
    mov x8,#220
    svc #0
    cbz x0,1f
    ret
1:  bl thread_entry
    brk #0
.size spawn_thread,.-spawn_thread
