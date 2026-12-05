#!/bin/bash
# Compare function symbols (name + size) from .gnu_debugdata of device and
# clean ELF files; equal sizes mean only layout moved, unequal sizes mean
# the code itself differs.
set -u
cd "$HOME/aosp-la64/logs/release-v0.3.0/overlay-diff"
CLANG=$(ls -d $HOME/aosp-la64/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r* | sort | tail -1)/bin
mkdir -p syms
for n in "$@"; do
  for side in device clean; do
    rm -f syms/$n.$side.xz syms/$n.$side.elf
    if $CLANG/llvm-objcopy --dump-section .gnu_debugdata=syms/$n.$side.xz $side/$n /dev/null 2>/dev/null; then
      xz -dc syms/$n.$side.xz > syms/$n.$side.elf
      $CLANG/llvm-nm -S --defined-only syms/$n.$side.elf | awk 'NF==4 {print $4, $2}' | sort > syms/$n.$side.syms
    else
      $CLANG/llvm-nm -S -D --defined-only $side/$n | awk 'NF==4 {print $4, $2}' | sort > syms/$n.$side.syms
    fi
  done
  total=$(wc -l < syms/$n.device.syms)
  changed=$(diff syms/$n.device.syms syms/$n.clean.syms | grep -c '^>')
  echo "== $n: $total symbols, $changed differ in size or presence"
  diff syms/$n.device.syms syms/$n.clean.syms | grep '^[<>]' | head -8
  $CLANG/llvm-readelf -S -W device/$n | awk '$2 ~ /^\./ {print $2, $6}' > syms/$n.device.sect
  $CLANG/llvm-readelf -S -W clean/$n | awk '$2 ~ /^\./ {print $2, $6}' > syms/$n.clean.sect
  echo "-- section sizes (device | clean)"
  diff syms/$n.device.sect syms/$n.clean.sect | grep '^[<>]' | head -10
done
