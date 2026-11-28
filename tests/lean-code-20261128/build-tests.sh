#!/bin/bash
# Dev box: like build.sh, but builds only the device tests and
# berberis_host_tests, never libberberis_arm64.so (safe while a benchmark
# uses the library in out/), and runs the host LoongArch64 assembler tests.
set -u
DIFF=$1
L=~/aosp-la64/logs/lean-code-20261128
mkdir -p $L
cd ~/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation
git checkout -- . && git clean -fdq optimizing_translator && git apply $DIFF || exit 1
P=~/aosp-la64/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r574158
git add -N . && git diff -U0 --no-color | python3 $P/share/clang/clang-format-diff.py -p1 -i -binary $P/bin/clang-format
git diff > $DIFF.f
git reset -q
cd ~/aosp-la64/lineage-waydroid-23.2
set +u
source build/envsetup.sh > /dev/null 2>&1
lunch lineage_waydroid_loongarch64-bp4a-userdebug > /dev/null 2>&1
m -j8 berberis_runtime_arm64_loongarch64_tests berberis_host_tests > $L/build-tests.log 2>&1 || {
    grep -m8 "error:" $L/build-tests.log
    exit 1
}
T=out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
H=$(find out/host/linux-x86 -name berberis_host_tests -type f -path "*nativetest64*" | head -1)
$H --gtest_filter='LoongArch64AssemblerTest.*' 2>&1 | grep -E "^\[  (PASSED|FAILED)|FAILED  \]" | head
