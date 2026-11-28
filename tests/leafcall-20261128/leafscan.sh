#!/bin/bash
# Host libc leaf check (dev box, from lineage-waydroid-23.2): FP/FCSR instructions,
# stack writes and branches leaving each of the eight mask-neutral functions.
L=${1:-out/target/product/waydroid_loongarch64/apex/com.android.runtime/lib64/bionic/libc.so}
llvm-nm-20 -D --defined-only -S $L | grep -E " (memcpy|memmove|memset|memcmp|strlen|strnlen|strcmp|strncmp)@" |
while read addr size type name; do
    f=${name%%@*}
    s=$((16#$addr)); e=$((s + 16#$size))
    d=$(llvm-objdump-20 -d --no-show-raw-insn --start-address=$s --stop-address=$e $L | grep -E '^ +[0-9a-f]+:')
    n=$(echo "$d" | wc -l)
    fp=$(echo "$d" | grep -cE ':\s+(f[a-z]|vf|xvf|movgr2fr|movfr2gr|movfcsr2gr|movgr2fcsr|movgr2cf|movcf2gr|bcnez|bceqz)')
    sp=$(echo "$d" | grep -cE '\$sp')
    regs=$(echo "$d" | grep -oE '\$(s[0-8]|fp|fs[0-7]|ra|tp|r21)\b' | sort -u | tr '\n' ' ')
    out=$(echo "$d" | awk -v s=$s -v e=$e '$2 ~ /^(b|bl|jirl|beqz|bnez|beq|bne|blt|bge|bltu|bgeu)$/ {print}' | grep -oE '<[^>]+>' | grep -v "<$f" | sort -u | tr '\n' ' ')
    echo "$f: $n insns, fp/fcsr $fp, \$sp uses $sp, callee-saved/ra/tp uses: [${regs}], branches out: [${out}]"
done
