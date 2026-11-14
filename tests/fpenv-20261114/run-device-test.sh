#!/bin/bash
# Push the Berberis device test binary into the Waydroid container and run it.
# Usage: run-device-test.sh LOG [gtest args...]
# Runs from ~/aosp-la64 on home-x64; the binary lands in the container's
# /data/local/tmp/loopfreq-20261114/ and the output in LOG (plus LOG.exit).
set -u
log=$1
shift
cd ~/aosp-la64
bin=${BIN:-lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests}
dir=/data/local/tmp/loopfreq-20261114
want=$(sha256sum "$bin" | cut -c1-64)
echo "${want:0:16}"
# Verify what the container will run: a failed upload must not leave an older
# binary to be tested in its place.
for attempt in 1 2 3; do
    scp -q "$bin" la64-root:/root/loopfreq-tests
    ssh la64-root "lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/sh -c 'mkdir -p $dir && cat > $dir/tests && chmod 0755 $dir/tests' < /root/loopfreq-tests"
    have=$(ssh la64-root "lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/sha256sum $dir/tests" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "staged binary mismatch (attempt $attempt): ${have:0:16}"
    [ $attempt = 3 ] && { echo 2 > "$log.exit"; echo "exit=2"; exit 2; }
    sleep 5
done
args=""
for a in "$@"; do args="$args '$a'"; done
ssh la64-root "lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/sh -c 'cd $dir && ${TEST_ENV:-} ./tests $args'" > "$log" 2>&1
echo $? > "$log.exit"
echo "exit=$(cat "$log.exit")"
grep -E "^\[  (PASSED|FAILED|SKIPPED) |tests? ran" "$log" | tail -4
