#!/bin/bash
# Rebuild the no-fix control and the final test binaries, then run the e2e
# test with the control and the device suites with the final binaries.
# envsetup.sh needs unset variables to stay unset: no "set -u".
cd ~/aosp-la64
L=$PWD/logs/fpsr-defer-20261115
B=lineage-waydroid-23.2/frameworks/libs/binary_translation
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
cp $B/lite_translator/arm64_to_loongarch64/unified_native.cc $L/unified_native.cc.keep
cp $B/lite_translator/arm64_to_loongarch64/lite_translate_region.cc $L/lite_translate_region.cc.keep
sed -i "s/if (n.op == Op::kWriteFpsr \&\& lazy_fpsr_enabled_) as_.Movgr2fcsrStatus/if (n.op == Op::kWriteFpsr \&\& (lazy_fpsr_ || deferred_fpsr_)) as_.Movgr2fcsrStatus/" $B/lite_translator/arm64_to_loongarch64/unified_native.cc
sed -i "s/        } else if (lazy_fpsr_) {/        } else if (deferred_fpsr_ \&\& (insn \& 32)) {/" $B/lite_translator/arm64_to_loongarch64/lite_translate_region.cc
(cd lineage-waydroid-23.2 && source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 berberis_runtime_arm64_loongarch64_tests > $L/build-nofix2.log 2>&1)
echo "nofix build exit=$?"
cp $T $L/nofix/
cp $L/unified_native.cc.keep $B/lite_translator/arm64_to_loongarch64/unified_native.cc
cp $L/lite_translate_region.cc.keep $B/lite_translator/arm64_to_loongarch64/lite_translate_region.cc
(cd $B && git diff --stat | tail -1)
(cd lineage-waydroid-23.2 && source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_aot_worker > $L/build-3.log 2>&1)
echo "final build exit=$?"
mkdir -p $L/defer && cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $L/defer/ && cp $T $L/defer/
sha256sum $L/defer/* | cut -c1-16
BIN=$L/nofix/berberis_runtime_arm64_loongarch64_tests bash logs/aot-idle-20261115/run-device-test.sh $L/test-nofix-e2e.log --gtest_filter="FpsrFlagsTest*"
grep -E "FPSR_FLAGS|Which is|run [0-9]" $L/test-nofix-e2e.log | head -8
bash $L/suites.sh
grep -h "FPSR_FLAGS" $L/test-default.log $L/test-prod.log $L/test-deferred.log
echo all-done
