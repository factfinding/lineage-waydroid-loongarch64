#!/bin/bash
# Builds the transition replica on home-x64 into ~/aosp-la64/logs/transition-replica/replica.
set -e
W=~/aosp-la64
SRC=$W/lineage-waydroid-loongarch64/tests/transition-replica-20261125
OUT=$W/logs/transition-replica
CC=$W/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang
SR=$W/benchmark-workspace/build-vector/sysroots/loongarch64
FLAGS="--target=loongarch64-linux-android10000 --sysroot=$SR -B$SR/usr/lib/loongarch64-linux-android/10000 -isystem $SR/usr/include/loongarch64-linux-android -fPIE -march=loongarch64 -mabi=lp64d -mlsx -mno-lasx"
mkdir -p $OUT
$CC $FLAGS -Xclang -target-feature -Xclang +lbt -c $SRC/transition_replica.S -o $OUT/replica.o
$CC $FLAGS -O2 -c $SRC/replica_main.c -o $OUT/main.o
$CC $FLAGS -L$SR/usr/lib/loongarch64-linux-android/10000 -nostdlib++ -pie $OUT/main.o $OUT/replica.o -o $OUT/replica
ls -l $OUT/replica
