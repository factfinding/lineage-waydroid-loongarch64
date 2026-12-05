#!/bin/bash
# Prepare out-release for resuming after the WSL crash of 2026-12-02 22:22:36.
# The ninja log is intact up to 22:22:34.7; zero-size outputs appear only in
# 22:22. Back up both ninja logs, drop the NUL tail of .ninja_log, and remove
# every build output written since 22:20 so that Ninja rebuilds them.
set -eu
out=$HOME/aosp-la64/lineage-waydroid-23.2/out-release
keep=$HOME/aosp-la64/logs/release-v0.3.0/crash-20261202
mkdir -p "$keep"
cd "$out"
python3 - .ninja_deps <<'PY'
import sys, re
data = open(sys.argv[1], 'rb').read()
runs = [m.start() for m in re.finditer(rb'\0{256,}', data)]
print('ninja_deps size', len(data), 'NUL runs >=256:', len(runs), runs[:5])
PY
cp -a .ninja_log "$keep/ninja_log.crashed"
cp -a .ninja_deps "$keep/ninja_deps.crashed"
python3 - .ninja_log <<'PY'
import sys
path = sys.argv[1]
data = open(path, 'rb').read()
nul = data.find(b'\0')
if nul >= 0:
    cut = data[:nul].rfind(b'\n') + 1
    open(path, 'r+b').truncate(cut)
    print('ninja_log truncated from', len(data), 'to', cut)
PY
find soong/.intermediates soong/metrics_aggregation target host soong/ndk_base.timestamp \
    -type f -newermt "2026-12-02 22:20" -print > "$keep/removed-files.txt"
wc -l < "$keep/removed-files.txt"
xargs -d '\n' rm -f < "$keep/removed-files.txt"
find soong/.intermediates target host -type f -size 0 \( -name '*.jar' -o -name '*.srcjar' -o -name '*.apk' -o -name '*.so' -o -name '*.o' -o -name '*.a' -o -name '*.zip' -o -name '*.dex' \) | wc -l
