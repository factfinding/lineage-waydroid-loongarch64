// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
// Freestanding ARM64 probe: run under QEMU and the actual Berberis shared library.
typedef unsigned long U;
typedef long S;
static S call(U nr, U a, U b, U c, U d, U e, U f) {
    register U x0 __asm__("x0")=a, x1 __asm__("x1")=b, x2 __asm__("x2")=c;
    register U x3 __asm__("x3")=d, x4 __asm__("x4")=e, x5 __asm__("x5")=f;
    register U x8 __asm__("x8")=nr;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x3),"r"(x4),"r"(x5),"r"(x8) : "memory");
    return x0;
}
static void die(int status) { call(94,status,0,0,0,0,0);__builtin_unreachable(); }
static void require(int ok, int status) { if (!ok) die(status); }
static volatile U signals, thread_done, child_tid;
static void handler(int sig) { if (sig==10) ++signals; }
void thread_entry(void) {
    child_tid=call(178,0,0,0,0,0,0);
    __atomic_store_n(&thread_done,1,__ATOMIC_RELEASE);
    call(93,0,0,0,0,0,0);
    __builtin_unreachable();
}
extern S spawn_thread(U flags, void* stack);
static unsigned char stack[65536] __attribute__((aligned(16)));
struct timespec { S sec,nsec; };
static U ns(void) { struct timespec t;require(call(113,1,(U)&t,0,0,0,0)==0,31);return t.sec*1000000000UL+t.nsec; }
static void pause_ms(U ms) { struct timespec t={0,(S)(ms*1000000)};call(101,(U)&t,0,0,0,0,0); }
static U ticks(void) { U v;__asm__ volatile("isb\nmrs %0,cntvct_el0" : "=r"(v));return v; }
static void flush(void* p) { __asm__ volatile("dc cvau,%0\ndsb ish\nic ivau,%0\ndsb ish\nisb" : : "r"(p) : "memory"); }
static void report_library(void) {
    static char buffer[4096];
    static const char path[]="/proc/self/maps", name[]="libberberis_arm64.so";
    S fd=call(56,(U)-100,(U)path,0,0,0,0);
    if (fd<0) return;
    unsigned used=0;
    for (;;) {
        S n=call(63,fd,(U)(buffer+used),sizeof(buffer)-used,0,0,0);
        if (n<=0) break;
        unsigned end=used+n, begin=0;
        for (unsigned i=0;i<end;++i) if (buffer[i]=='\n') {
            for (unsigned j=begin;j+sizeof(name)-1<=i;++j) {
                unsigned k=0;while(k<sizeof(name)-1 && buffer[j+k]==name[k])++k;
                if (k==sizeof(name)-1) { call(64,2,(U)(buffer+begin),i-begin+1,0,0,0);break; }
            }
            begin=i+1;
        }
        used=end-begin;
        for (unsigned i=0;i<used;++i)buffer[i]=buffer[begin+i];
        if (used==sizeof(buffer)) used=0;
    }
    call(57,fd,0,0,0,0,0);
}
void _start(void) {
    report_library();
    U pid=call(172,0,0,0,0,0,0),tid=call(178,0,0,0,0,0,0);
    require(pid>0 && tid>0,1);
    require(call(64,(U)-1,0,0,0,0,0)==-9,2);
    for (unsigned i=0;i<1000;++i) require(call(172,0,0,0,0,0,0)==(S)pid,3);
    U fpcr,fpsr;
    __asm__ volatile("msr fpcr,xzr\nmsr fpsr,xzr\nisb\nmrs %0,fpcr\nmrs %1,fpsr" : "=r"(fpcr),"=r"(fpsr));
    require(fpcr==0 && fpsr==0,4);
    U freq;__asm__ volatile("mrs %0,cntfrq_el0" : "=r"(freq));
    U t0=ns(),c0=ticks();pause_ms(8);U c1=ticks(),t1=ns();
    require(freq>0 && c1>c0,5);
    U measured=(c1-c0)*1000000000UL/freq,elapsed=t1-t0;
    require(measured+3000000>elapsed && measured<elapsed+3000000,6);
    unsigned* code=(void*)call(222,0,4096,7,0x22,(U)-1,0);
    require((U)code<(U)-4095,7);
    code[1]=0xd65f03c0;
    for (unsigned i=0;i<128;++i) {
        code[0]=0xd2800000 | ((i+1)<<5); // MOV x0,#i+1, same address each iteration.
        flush(code);
        require(((U(*)(void))code)()==i+1,8);
    }
    __asm__ volatile("dc civac,%0\ndsb ish\nisb" : : "r"(code) : "memory");
    require(call(215,(U)code,4096,0,0,0,0)==0,9);
    struct { U handler,flags,restorer,mask; } action={(U)handler,0x10000000,0,0};
    require(call(134,10,(U)&action,0,8,0,0)==0,10);
    require(call(130,tid,10,0,0,0,0)==0,11);
    require(signals==1,12);
    int pipefd[2];require(call(59,(U)pipefd,0,0,0,0,0)==0,13);
    S child=call(220,17,0,0,0,0,0);
    require(child>=0,14);
    if (!child) {
        pause_ms(20);call(129,pid,10,0,0,0,0);pause_ms(20);
        char v=0x5a;require(call(64,pipefd[1],(U)&v,1,0,0,0)==1,15);
        call(93,0,0,0,0,0,0);__builtin_unreachable();
    }
    char value=0;require(call(63,pipefd[0],(U)&value,1,0,0,0)==1 && value==0x5a,16);
    require(signals==2,17);int status=-1;
    require(call(260,child,(U)&status,0,0,0,0)==child && status==0,18);
    require(spawn_thread(0x50f00,stack+sizeof(stack))>0,19);
    U deadline=ns()+2000000000;
    while (!__atomic_load_n(&thread_done,__ATOMIC_ACQUIRE) && ns()<deadline) pause_ms(1);
    require(thread_done && child_tid!=tid,20);
    // Let the independent guest thread complete its exit compatibility path.
    pause_ms(10);
    static const char ok[]="runtime boundaries: syscall, signal/restart, fork/thread, clock, self-modifying code OK\n";
    require(call(64,1,(U)ok,sizeof(ok)-1,0,0,0)==sizeof(ok)-1,21);
    die(0);
}
