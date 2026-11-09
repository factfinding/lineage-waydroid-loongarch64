#!/bin/bash
set -o pipefail
export PYTHONPATH=/home/noctis/aosp-la64/logs/vulkan-render-20261025/tools/root/usr/lib/python3/dist-packages:/usr/lib/python3/dist-packages
cd /home/noctis/aosp-la64/lineage-waydroid-23.2
source build/envsetup.sh
lunch lineage_waydroid_loongarch64-bp4a-userdebug
m -j8 vulkan.radeon systemimage vendorimage
rc=$?
printf '%s\n' "$rc" > /home/noctis/aosp-la64/logs/vulkan-render-20261025/resume-20261026/product-build.exit
exit "$rc"
