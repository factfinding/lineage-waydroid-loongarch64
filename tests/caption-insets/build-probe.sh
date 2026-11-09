#!/bin/bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
workspace="$(dirname "$repo")"
out="${1:?Usage: build-probe.sh OUTPUT_DIRECTORY}"
mkdir -p "$out/classes" "$out/dex"
out="$(cd "$out" && pwd)"
export JAVA_HOME="$workspace/lineage-waydroid-23.2/prebuilts/jdk/jdk21/linux-x86"
export PATH="$JAVA_HOME/bin:$PATH"
build_tools="$workspace/android-sdk/build-tools/36.1.0"
android="$workspace/android-sdk/platforms/android-36/android.jar"
javac --release 11 -cp "$android" -d "$out/classes" "$repo"/tests/caption-insets/app/*.java
mapfile -t classes < <(find "$out/classes" -name '*.class' | sort)
"$build_tools/d8" --lib "$android" --min-api 26 --output "$out/dex" "${classes[@]}"
"$build_tools/aapt2" link -I "$android" --manifest "$repo/tests/caption-insets/app/AndroidManifest.xml" \
    --min-sdk-version 26 --target-sdk-version 35 -o "$out/unsigned.apk"
zip -q -j "$out/unsigned.apk" "$out/dex/classes.dex"
"$build_tools/zipalign" -f 4 "$out/unsigned.apk" "$out/aligned.apk"
if [ ! -e "$out/debug.keystore" ]; then
    keytool -genkeypair -keystore "$out/debug.keystore" -storepass android -keypass android \
        -alias androiddebugkey -dname 'CN=Seamless Probe' -keyalg RSA -validity 3650 >/dev/null 2>&1
fi
"$build_tools/apksigner" sign --ks "$out/debug.keystore" --ks-pass pass:android \
    --key-pass pass:android --out "$out/caption-probe.apk" "$out/aligned.apk"
