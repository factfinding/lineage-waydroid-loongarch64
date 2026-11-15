#!/bin/bash
# Build the hwcomposer from the current source (no changes) and compare with
# the deployed overlay (37ae5e3b, 2026-10-25). Also list its NEEDED libraries
# and check them against the device's vendor/system.
cd ~/aosp-la64/lineage-waydroid-23.2
L=~/aosp-la64/logs/hwc-fd-20261115
mkdir -p $L
OUT=out/target/product/waydroid_loongarch64
cp $OUT/vendor/lib64/hw/hwcomposer.waydroid.so $L/hwcomposer.waydroid.so.20261025 2>/dev/null
(source build/envsetup.sh >/dev/null && lunch lineage_waydroid_loongarch64-bp4a-userdebug >/dev/null 2>&1 && m -j8 hwcomposer.waydroid > $L/build-baseline.log 2>&1)
echo "build exit=$?"
grep -E "error:|FAILED" $L/build-baseline.log | head -5
sha256sum $L/hwcomposer.waydroid.so.20261025 $OUT/vendor/lib64/hw/hwcomposer.waydroid.so | cut -c1-16,66-
cp $OUT/vendor/lib64/hw/hwcomposer.waydroid.so $L/hwcomposer.waydroid.so.head
llvm=$(ls -d prebuilts/clang/host/linux-x86/clang-*/bin | tail -1)
$llvm/llvm-readelf -d $L/hwcomposer.waydroid.so.head | grep NEEDED | sed 's/.*\[\(.*\)\]/\1/' > $L/needed-head.txt
$llvm/llvm-readelf -d $L/hwcomposer.waydroid.so.20261025 | grep NEEDED | sed 's/.*\[\(.*\)\]/\1/' > $L/needed-deployed.txt
echo "== NEEDED only in head:"; comm -13 <(sort $L/needed-deployed.txt) <(sort $L/needed-head.txt)
echo "== NEEDED only in deployed:"; comm -23 <(sort $L/needed-deployed.txt) <(sort $L/needed-head.txt)
