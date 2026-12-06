#!/bin/bash
# On the dev box: build identity-probe (LoongArch64 Android executable) against
# the out-release NDK sysroot and bionic crt objects.
set -eu
T=~/aosp-la64/lineage-waydroid-23.2
D=~/aosp-la64/lineage-waydroid-loongarch64/tests/vulkan-identity-20261206
S=$T/out-release/soong/ndk/sysroot
L=$S/usr/lib/loongarch64-linux-android/current
I=$T/out-release/soong/.intermediates/bionic/libc
cp -n ~/aosp-la64/logs/vulkan-identity-20261029/field_hashes.h $D/
$T/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang -std=c11 -D_GNU_SOURCE -Wall -Wextra -Werror \
    --target=loongarch64-linux-android36 --sysroot=$S -isystem $S/usr/include/loongarch64-linux-android \
    -O2 -fPIE -pie -nostartfiles -Wl,--dynamic-linker=/system/bin/linker64 \
    $I/crtbegin_dynamic/android_loongarch64/crtbegin_dynamic.o $D/identity-probe.c -L$L -lvulkan -lc \
    $I/crtend_android/android_loongarch64/crtend_android.o -o ~/aosp-la64/logs/release-v0.3.0/identity-probe
file ~/aosp-la64/logs/release-v0.3.0/identity-probe
sha256sum ~/aosp-la64/logs/release-v0.3.0/identity-probe
