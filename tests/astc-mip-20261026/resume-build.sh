#!/bin/bash
set -u
export PYTHONPATH=/home/noctis/aosp-la64/logs/vulkan-render-20261025/tools/root/usr/lib/python3/dist-packages
export PATH=/home/noctis/aosp-la64/lineage-waydroid-23.2/prebuilts/build-tools/linux-x86/bin:/home/noctis/.local/bin:/home/noctis/.cargo/bin:/usr/bin:/usr/local/bin:$PATH
cd /home/noctis/aosp-la64/lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/obj/MESON_MESA3D
/usr/bin/python3 -m mesonbuild.mesonmain setup ./build --cross-file ../MESON_MESA3D_GEN/aosp_cross --buildtype=release -Dplatforms=android -Dplatform-sdk-version=36 -Dgallium-drivers=llvmpipe,svga,virgl,radeonsi,zink -Dvulkan-drivers=swrast,virtio,amd -Dgbm=enabled -Dgbm-backends-path=/vendor/lib64 -Degl=enabled -Dllvm=enabled -Dcpp_rtti=false -Dlmsensors=disabled -Dandroid-libbacktrace=disabled -Dgallium-va=disabled -Dvideo-codecs=all -Dxmlconfig=enabled -Dallow-kcmp=enabled -Dmesa-clc=auto -Dprecomp-compiler=auto
rc=$?
if [ "$rc" = 0 ]; then ninja -j8 -C build src/amd/vulkan/libvulkan_radeon.so; rc=$?; fi
printf '%s\n' "$rc" > /home/noctis/aosp-la64/logs/vulkan-render-20261025/resume-build.exit
exit "$rc"
