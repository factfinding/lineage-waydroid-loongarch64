#!/bin/bash
# Resume the clean v0.3.0 release build in out-release (after the 22:22 crash).
cd "$HOME/aosp-la64" || exit 1
logs=logs/release-v0.3.0
export PATH="$HOME/.local/bin:$PATH"
date +%FT%T > $logs/clean-build.resume
OUT_DIR=out-release bash lineage-waydroid-loongarch64/scripts/build-images.sh \
    "$HOME/aosp-la64/lineage-waydroid-23.2" \
    "$HOME/aosp-la64/lineage-waydroid-23.2/out-release/release-v0.3.0" \
    > $logs/clean-build.log 2>&1
echo $? > $logs/clean-build.done
