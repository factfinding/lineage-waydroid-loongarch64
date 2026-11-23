#!/bin/bash
# Builds the pointer event probe (org.waydroid.touchcompatprobe) with the SDK tools.
set -euo pipefail
root=/home/noctis/aosp-la64
export JAVA_HOME="$root/lineage-waydroid-23.2/prebuilts/jdk/jdk21/linux-x86"
export PATH="$JAVA_HOME/bin:$PATH"
tools="$root/android-sdk/build-tools/36.1.0"
android="$root/android-sdk/platforms/android-36/android.jar"
src="$root/lineage-waydroid-loongarch64/tests/touch-click-20261123/app"
out="$root/logs/touch-click-20261123/app"
rm -rf "$out/classes" "$out/dex"
mkdir -p "$out/classes" "$out/dex"
javac --release 11 -cp "$android" -d "$out/classes" "$src/MainActivity.java"
"$tools/d8" --lib "$android" --min-api 26 --output "$out/dex" $(find "$out/classes" -name '*.class')
"$tools/aapt2" link -I "$android" --manifest "$src/AndroidManifest.xml" --min-sdk-version 26 \
    --target-sdk-version 36 -o "$out/unsigned.apk"
zip -q -j "$out/unsigned.apk" "$out/dex/classes.dex"
"$tools/zipalign" -f 4 "$out/unsigned.apk" "$out/aligned.apk"
# The 2026-09-19 probe's key, so the package can be updated in place.
cp -n "$root/logs/helper-touch-20260919/app/debug.keystore" "$out/debug.keystore"
"$tools/apksigner" sign --ks "$out/debug.keystore" --ks-pass pass:android --key-pass pass:android \
    --out "$out/touch-probe.apk" "$out/aligned.apk"
sha256sum "$out/touch-probe.apk" | cut -c1-16
