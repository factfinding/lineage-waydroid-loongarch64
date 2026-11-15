#!/bin/bash
# Build the AOT budget/retry change: library, device tests and AOT executables.
# envsetup.sh needs unset variables to stay unset: no "set -u".
cd ~/aosp-la64
L=$PWD/logs/aot-control-20261115
mkdir -p $L
B=lineage-waydroid-23.2/frameworks/libs/binary_translation
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
CF=$(ls lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-*/bin/clang-format 2>/dev/null | tail -1)
(cd $B && for f in runtime/arm64/aot/{control.cc,control.h,control_test.cc,private_service.cc,private_service.h,system_service.cc,system_service.h,service.cc,compiler.cc} runtime_primitives/include/berberis/runtime_primitives/mapped_aot.h; do ../../../../$CF -i --style=file $f; done; git diff --stat | tail -1)
(cd lineage-waydroid-23.2 && source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_aot berberis_aot_worker > $L/build.log 2>&1)
rc=$?
echo "build exit=$rc"
[ $rc = 0 ] || { grep -E "error|FAILED" $L/build.log | head -20; exit 1; }
mkdir -p $L/out && cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $T $L/out/
sha256sum $L/out/* | cut -c1-16
