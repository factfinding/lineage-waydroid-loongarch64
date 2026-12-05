#!/bin/bash
# Compare device overlay ELF files with the clean build after dropping the
# GNU build-id note, and APKs entry by entry (name + CRC).
set -u
cd "$HOME/aosp-la64/logs/release-v0.3.0/overlay-diff"
P=$HOME/aosp-la64/lineage-waydroid-23.2/out-release/target/product/waydroid_loongarch64
CLANG=$(ls -d $HOME/aosp-la64/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r* | sort | tail -1)/bin
mkdir -p clean nobid
declare -A src=(
  [vendor.waydroid.task@1.0-service]=$P/system/bin/hw/vendor.waydroid.task@1.0-service
  [surfaceflinger]=$P/system/bin/surfaceflinger
  [libberberis_arm64.so]=$P/system/lib64/libberberis_arm64.so
  [hwcomposer.waydroid.so]=$P/vendor/lib64/hw/hwcomposer.waydroid.so
  [vulkan.radeon.so]=$P/vendor/lib64/hw/vulkan.radeon.so
  [vendor.waydroid.window@1.3.so]=$P/vendor/lib64/vendor.waydroid.window@1.3.so
  [vendor.waydroid.window@1.4.so]=$P/vendor/lib64/vendor.waydroid.window@1.4.so
  [BerberisAotManager.apk]=$P/system/priv-app/BerberisAotManager/BerberisAotManager.apk
)
for name in "${!src[@]}"; do
  cp -a "${src[$name]}" clean/$name
  a=device/$name b=clean/$name
  sa=$(stat -c %s $a) sb=$(stat -c %s $b)
  nbytes=$(cmp -l $a $b 2>/dev/null | wc -l)
  case $name in
  *.apk)
    if diff <(unzip -v $a | awk 'NR>3 && $8 {print $7, $8}' | sort) <(unzip -v $b | awk 'NR>3 && $8 {print $7, $8}' | sort) > /dev/null; then
      verdict="entries identical (name+CRC)"
    else
      verdict="ENTRIES DIFFER: $(diff <(unzip -v $a | awk 'NR>3 && $8 {print $7, $8}' | sort) <(unzip -v $b | awk 'NR>3 && $8 {print $7, $8}' | sort) | grep '^[<>]' | head -4 | tr '\n' ' ')"
    fi ;;
  *)
    ba=$($CLANG/llvm-readelf -n $a | awk '/Build ID/ {print $3}')
    bb=$($CLANG/llvm-readelf -n $b | awk '/Build ID/ {print $3}')
    $CLANG/llvm-objcopy --remove-section=.note.gnu.build-id $a nobid/$name.device
    $CLANG/llvm-objcopy --remove-section=.note.gnu.build-id $b nobid/$name.clean
    if cmp -s nobid/$name.device nobid/$name.clean; then
      verdict="identical without build-id (device ${ba:0:12}.. clean ${bb:0:12}..)"
    else
      verdict="DIFFER without build-id: $(cmp -l nobid/$name.device nobid/$name.clean | wc -l) bytes"
    fi ;;
  esac
  printf '%-36s %9s %9s %7s  %s\n' "$name" "$sa" "$sb" "$nbytes" "$verdict"
done
