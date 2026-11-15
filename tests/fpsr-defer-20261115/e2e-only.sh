#!/bin/bash
# Rebuild the test binary after a test-only change and rerun the e2e test in
# the three configurations of suites.sh.
cd ~/aosp-la64
L=$PWD/logs/fpsr-defer-20261115
(cd lineage-waydroid-23.2 && source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 berberis_runtime_arm64_loongarch64_tests > $L/build-4.log 2>&1)
echo "build exit=$?"
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests $L/defer/
PROD=$(grep -A5 '^PROD=' $L/suites.sh | tr -d '\\n' | sed 's/^PROD="//; s/".*//')
bash logs/aot-idle-20261115/run-device-test.sh $L/test-e2e-default.log --gtest_filter="FpsrFlagsTest*"
TEST_ENV="$PROD BERBERIS_DEFERRED_FPSR_FLAGS=0" bash logs/aot-idle-20261115/run-device-test.sh $L/test-e2e-prod.log --gtest_filter="FpsrFlagsTest*"
TEST_ENV="$PROD BERBERIS_DEFERRED_FPSR_FLAGS=1" bash logs/aot-idle-20261115/run-device-test.sh $L/test-e2e-deferred.log --gtest_filter="FpsrFlagsTest*"
grep -H "FPSR_FLAGS\|Which is\|^run \|OK \] Fpsr\|FAILED  \] Fpsr" $L/test-e2e-*.log | head -20
echo all-done
