#!/bin/bash

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source_dir="$(cd "$script_dir/.." && pwd)"
android_root="$(cd "${1:?Usage: $0 <android-source> [dist-dir]}" && pwd)"
# A release builds in a fresh OUT_DIR: an incremental out/ can keep outputs of
# sources that were later restored with their old modification times.
# Relative OUT_DIR values are relative to the Android source, as for Soong.
out_arg="${OUT_DIR:-out}"
case "$out_arg" in
    /*) out_dir="$out_arg" ;;
    *) out_dir="$android_root/$out_arg" ;;
esac
dist_dir="${2:-$out_dir/release-v$(<"$source_dir/VERSION")}"
product_out="$out_dir/target/product/waydroid_loongarch64"
host_gcc_sysroot_lib="$android_root/prebuilts/gcc/linux-x86/host/x86_64-linux-glibc2.17-4.8/sysroot/usr/lib"
host_compat_lib="$out_dir/host/linux-x86/lib64"

mkdir -p "$dist_dir"
mkdir -p "$host_compat_lib"
ln -sfn "$host_gcc_sysroot_lib/libncurses.so.5.9" \
    "$host_compat_lib/libncurses.so.5"
ln -sfn "$host_gcc_sysroot_lib/libtinfo.so.5.9" \
    "$host_compat_lib/libtinfo.so.5"
(
    cd "$android_root"
    export OUT_DIR="$out_arg"
    # LLVM host tools built by Soong retain the Android GCC sysroot's ncurses
    # 5 ABI. Ubuntu 24.04 no longer installs that ABI system-wide, so use the
    # copy already pinned in the Android source tree.
    set +u
    source build/envsetup.sh
    lunch lineage_waydroid_loongarch64-bp4a-userdebug
    m -j8 systemimage vendorimage
    repo manifest -r -o "$dist_dir/manifest.xml"
)

for image in system.img vendor.img; do
    test -f "$product_out/$image"
    install -m 0644 "$product_out/$image" "$dist_dir/$image"
done
sha256sum "$dist_dir/system.img" "$dist_dir/vendor.img" \
    > "$dist_dir/SHA256SUMS-images"

echo "Images and pinned manifest are in $dist_dir"
