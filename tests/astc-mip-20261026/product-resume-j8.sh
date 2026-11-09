#!/bin/bash
set -e
export PYTHONPATH=/home/noctis/aosp-la64/logs/vulkan-render-20261025/tools/root/usr/lib/python3/dist-packages:/usr/lib/python3/dist-packages
export PATH=/home/noctis/aosp-la64/lineage-waydroid-23.2/prebuilts/build-tools/linux-x86/bin:/home/noctis/.local/bin:/usr/bin:/bin:$PATH
cd /home/noctis/aosp-la64/lineage-waydroid-23.2
ninja -j8 -C out/target/product/waydroid_loongarch64/obj/MESON_MESA3D/build
touch out/target/product/waydroid_loongarch64/obj/MESON_MESA3D/.build.timestamp
bash /home/noctis/aosp-la64/logs/vulkan-render-20261025/resume-20261026/product-build.sh
