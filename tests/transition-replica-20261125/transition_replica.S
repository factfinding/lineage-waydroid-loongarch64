// Native LA64 replica of the translated call kernel (insnmix `call`, JIT hot
// regions, tests/insnmix-20261124/hot-call/): per iteration three regions,
// the call site, the leaf and the return point, each with the translated
// sequence of state loads/stores, frame adjustment, LBT flag computation,
// guest stack loads, signal poll and slot/table dispatch. Each knob removes
// one factor, to find out which costs the cycles.
//
// uint64_t NAME(uint64_t* state, uint64_t iterations, uint64_t* cells,
//               uint64_t* guest_stack)
//   state: 128 words (offsets as ThreadState: x0 0, x1 8, x8 64, x19 152,
//          x20 160, x29 232, x30 240, sp 264, flags 248, pending 864)
//   cells: 64 words, filled here: [0] call-site exit slot, [1] return-point
//          exit slot, [2..3] first-level table, [8..] second-level table
//
// Knobs: slot (1: materialized slot address, load, jr, RET through the
// two-level table; 2: one load from a known cell, jr; 3: jr to a register
// that already holds the target; 0: direct b), poll, state (ThreadState
// loads/stores), frame (addi.d sp), lbt (flag computation), gmem (guest stack
// loads; 2: the address is sanitized once and the offsets are folded
// into the loads).

    .text
.macro LI0 reg
    lu12i.w \reg, 0
    ori \reg, \reg, 0
    lu32i.d \reg, 0
    lu52i.d \reg, \reg, 0
.endm

.macro POLL poll
.if \poll
    ld.bu $t0, $s8, 864
    addi.d $t1, $zero, 2
    beq $t0, $t1, 9f
    nop
.endif
.endm

.macro REPLICA name, slot, poll, state, frame, lbt, gmem
    .globl \name
    .type \name, @function
    .p2align 4
\name:
    addi.d $sp, $sp, -64
    st.d $s0, $sp, 0
    st.d $s1, $sp, 8
    st.d $s2, $sp, 16
    st.d $s7, $sp, 24
    st.d $s8, $sp, 32
    st.d $s3, $sp, 40
    st.d $s4, $sp, 48
    st.d $s5, $sp, 56
    move $s8, $a0
    move $s0, $a1
    move $s1, $a2
    move $s2, $a3
    la.local $t0, 2f
    st.d $t0, $s1, 0
    la.local $t0, 1f
    st.d $t0, $s1, 8
    addi.d $t0, $s1, 64
    st.d $t0, $s1, 24          // first-level[1] -> second-level table
    la.local $t0, 3f
    st.d $t0, $s1, 128         // second-level[8] -> return point
    la.local $s3, 2f
    la.local $s4, 3f
    la.local $s5, 1f
    la.local $t0, \name\()_lit0
    st.d $s1, $t0, 0
    addi.d $t1, $s1, 8
    la.local $t0, \name\()_lit1
    st.d $t1, $t0, 0
    lu12i.w $s7, 0x1000        // call-site guest PC 0x1000000
    .p2align 4
1:  // Call site: BL leaf.
    addi.d $s0, $s0, -1
    beqz $s0, 9f
.if \frame
    addi.d $sp, $sp, -32
.endif
    addi.d $t2, $s7, 8
.if \state
    ld.d $t0, $s8, 160
    st.d $t0, $s8, 8
    st.d $t2, $s8, 240
.endif
    addi.d $s7, $s7, 872
.if \frame
    addi.d $sp, $sp, 32
.endif
    POLL \poll
.if \slot == 1
    LI0 $t0
    add.d $t0, $t0, $s1
    ld.d $t0, $t0, 0
    jr $t0
.elseif \slot == 2
    ld.d $t0, $s1, 0
    jr $t0
.elseif \slot == 3
    jr $s3
.elseif \slot == 4
    addi.d $t3, $zero, 0
    addi.d $t4, $zero, 0
    addi.d $t5, $zero, 0
    addi.d $t6, $zero, 0
    add.d $t0, $s1, $t3
    ld.d $t0, $t0, 0
    jr $t0
.elseif \slot == 5
    pcalau12i $t0, %pc_hi20(\name\()_lit0)
    ld.d $t0, $t0, %pc_lo12(\name\()_lit0)
    ld.d $t0, $t0, 0
    jr $t0
.else
    b 2f
.endif
    .p2align 4
2:  // Leaf: x0 = x0 * 3 + x1, RET.
.if \state
    ld.d $a1, $s8, 0
    ld.d $a3, $s8, 8
    ld.d $a2, $s8, 240
.else
    move $a2, $t2
.endif
    slli.d $a0, $a1, 1
    add.d $a0, $a1, $a0
    add.d $a1, $a0, $a3
    move $s7, $a2
.if \state
    st.d $a1, $s8, 0
    st.d $a0, $s8, 64
.endif
    POLL \poll
.if \slot == 1
    LI0 $t0
    add.d $t0, $t0, $s1
    addi.d $t0, $t0, 16
    bstrpick.d $t1, $s7, 47, 24
    alsl.d $t0, $t1, $t0, 3
    ld.d $t0, $t0, 0
    bstrpick.d $t1, $s7, 23, 0
    alsl.d $t0, $t1, $t0, 3
    ld.d $t0, $t0, 0
    jr $t0
.elseif \slot == 2
    ld.d $t0, $s1, 128
    jr $t0
.elseif \slot == 3
    jr $s4
.elseif \slot >= 4
    LI0 $t0
    add.d $t0, $t0, $s1
    addi.d $t0, $t0, 16
    bstrpick.d $t1, $s7, 47, 24
    alsl.d $t0, $t1, $t0, 3
    ld.d $t0, $t0, 0
    bstrpick.d $t1, $s7, 23, 0
    alsl.d $t0, $t1, $t0, 3
    ld.d $t0, $t0, 0
    jr $t0
.else
    b 3f
.endif
    .p2align 4
3:  // Return point: restore x19/x20/x29/x30 from the guest stack, loop test.
.if \frame
    addi.d $sp, $sp, -32
.endif
.if \state
    ld.d $t6, $s8, 152
    ld.d $t4, $s8, 160
    ld.d $t2, $s8, 264
.else
    move $t2, $s2
.endif
    addi.d $t4, $t4, 1
.if \lbt
    x86sub.d $t6, $t4
    armmfflag $t5, 57
    bstrpick.d $t5, $t5, 31, 28
    xori $t5, $t5, 2
    setarmj $t3, 1
    bne $t3, $zero, 4f
    nop
4:
.endif
.if \gmem == 2
    bstrpick.d $t0, $t2, 55, 0
    ld.d $t7, $t0, 16
    ld.d $t3, $t0, 24
    ld.d $t6, $t0, 0
    ld.d $t4, $t0, 8
    move $s7, $t4
.elseif \gmem
    addi.d $t3, $t2, 16
    bstrpick.d $t0, $t3, 55, 0
    ld.d $t7, $t0, 0
    addi.d $t3, $t3, 8
    bstrpick.d $t0, $t3, 55, 0
    ld.d $t3, $t0, 0
    bstrpick.d $t0, $t2, 55, 0
    ld.d $t6, $t0, 0
    addi.d $t4, $t2, 8
    bstrpick.d $t0, $t4, 55, 0
    ld.d $t4, $t0, 0
    move $s7, $t4
.else
    lu12i.w $s7, 0x1000
.endif
.if \state
    st.d $t3, $s8, 152
    st.d $t7, $s8, 160
    st.d $t6, $s8, 232
    st.d $t4, $s8, 240
    st.d $t2, $s8, 264
.if \lbt
    st.h $t5, $s8, 248
.endif
.endif
.if \frame
    addi.d $sp, $sp, 32
.endif
    POLL \poll
.if \slot == 1
    LI0 $t0
    add.d $t0, $t0, $s1
    ld.d $t0, $t0, 8
    jr $t0
.elseif \slot == 2
    ld.d $t0, $s1, 8
    jr $t0
.elseif \slot == 3
    jr $s5
.elseif \slot == 4
    addi.d $t3, $zero, 0
    addi.d $t4, $zero, 0
    addi.d $t5, $zero, 0
    addi.d $t6, $zero, 0
    add.d $t0, $s1, $t3
    ld.d $t0, $t0, 8
    jr $t0
.elseif \slot == 5
    pcalau12i $t0, %pc_hi20(\name\()_lit1)
    ld.d $t0, $t0, %pc_lo12(\name\()_lit1)
    ld.d $t0, $t0, 0
    jr $t0
.else
    b 1b
.endif
9:
    move $a0, $s0
    ld.d $s0, $sp, 0
    ld.d $s1, $sp, 8
    ld.d $s2, $sp, 16
    ld.d $s7, $sp, 24
    ld.d $s8, $sp, 32
    ld.d $s3, $sp, 40
    ld.d $s4, $sp, 48
    ld.d $s5, $sp, 56
    addi.d $sp, $sp, 64
    jr $ra
    .size \name, .-\name
    .pushsection .data
    .p2align 3
\name\()_lit0: .dword 0
\name\()_lit1: .dword 0
    .popsection
.endm

    REPLICA replica_base,     1, 1, 1, 1, 1, 1
    REPLICA replica_noslot,   0, 1, 1, 1, 1, 1
    REPLICA replica_nopoll,   1, 0, 1, 1, 1, 1
    REPLICA replica_nostate,  1, 1, 0, 1, 1, 1
    REPLICA replica_noframe,  1, 1, 1, 0, 1, 1
    REPLICA replica_nolbt,    1, 1, 1, 1, 0, 1
    REPLICA replica_nogmem,   1, 1, 1, 1, 1, 0
    REPLICA replica_onlyslot, 1, 0, 0, 0, 0, 0
    REPLICA replica_onlystate,0, 0, 1, 0, 0, 0
    REPLICA replica_onlylbt,  0, 0, 0, 0, 1, 0
    REPLICA replica_onlygmem, 0, 0, 0, 0, 0, 1
    REPLICA replica_min,      0, 0, 0, 0, 0, 0
    REPLICA replica_slotload, 2, 1, 1, 1, 1, 1
    REPLICA replica_slotreg,  3, 1, 1, 1, 1, 1
    REPLICA replica_onlyslotload, 2, 0, 0, 0, 0, 0
    REPLICA replica_onlyslotreg,  3, 0, 0, 0, 0, 0
    REPLICA replica_foldgmem, 1, 1, 1, 1, 1, 2
    REPLICA replica_slotload_foldgmem, 2, 1, 1, 1, 1, 2
    REPLICA replica_hot, 1, 1, 1, 1, 1, 0
    REPLICA replica_hot_noslot, 0, 1, 1, 1, 1, 0
    REPLICA replica_hot_slotreg, 3, 1, 1, 1, 1, 0
    REPLICA replica_hot_slotload, 2, 1, 1, 1, 1, 0
    REPLICA replica_hot_indep, 4, 1, 1, 1, 1, 0
    REPLICA replica_hot_literal, 5, 1, 1, 1, 1, 0
