#!/bin/bash
# Build the protocol 2 reconcile fix: library, device tests, AOT executables
# and the package manager app (compile check only; it ships with the system image).
# envsetup.sh needs unset variables to stay unset: no "set -u".
cd ~/aosp-la64
L=$PWD/logs/reconcile-20261122
mkdir -p $L
B=lineage-waydroid-23.2/frameworks/libs/binary_translation
P=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$P/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
CF=$(ls lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-*/bin/clang-format 2>/dev/null | tail -1)
(cd $B && for f in runtime/arm64/aot/{system_service.cc,system_service.h,transport.cc,verity_test.cc}; do ../../../../$CF -i --style=file $f; done; git diff --stat | tail -1)
(cd lineage-waydroid-23.2 && source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_aot berberis_aot_worker BerberisAotManager > $L/build.log 2>&1)
rc=$?
echo "build exit=$rc"
[ $rc = 0 ] || { grep -E "error|FAILED" $L/build.log | head -20; exit 1; }
mkdir -p $L/out && cp $P/system/lib64/libberberis_arm64.so $T $L/out/
ls -la $(find $P -name BerberisAotManager.apk | head -1)
sha256sum $L/out/* | cut -c1-16
