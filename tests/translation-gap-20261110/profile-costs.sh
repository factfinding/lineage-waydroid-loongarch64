#!/bin/bash
# Sample translated benchmark processes with the cost-map diagnostics library
# staged privately in /data/local/tmp/tg-costmap (system library untouched).
# Usage: profile-costs.sh OUTPUT_DIR BENCH_REMOTE_DIR case...
# Each case is "name:binary:args" (args comma separated).
set -eu

out=$1
bench=$2
shift 2
mkdir -p "$out"
L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
DATA=/home/noctis/.local/share/waydroid/data/local/tmp
ENV="BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_HOT_PROFILE_DIR= \
BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0 BERBERIS_GEAR_SWITCH_THRESHOLD=1000 \
BERBERIS_JIT_THRESHOLD=4 BERBERIS_REGION_BUNDLES=0 BERBERIS_COST_MAP=1 BERBERIS_PROFILING=1 \
LD_LIBRARY_PATH=/data/local/tmp/tg-costmap"

ssh la64-root "mkdir -p /root/tg-profile"
for spec in "$@"; do
    IFS=: read -r name binary args <<< "$spec"
    args=${args//,/ }
    for variant in lite unified; do
        unified=0
        [ "$variant" = unified ] && unified=1
        stem="$name-$variant"
        echo "profile $stem"
        ssh la64-root "
set -eu
rm -f $DATA/perf-*.map $DATA/berberis-costs-*.map
perf record -q -F 9999 -e cycles -o /root/tg-profile/$stem.data -- \
  $L /system/bin/taskset 1 /system/bin/env $ENV BERBERIS_UNIFIED_NATIVE=$unified \
  /system/bin/berberis_program_runner_arm64 $bench/aarch64/$binary $args > /root/tg-profile/$stem.stdout
perf script -i /root/tg-profile/$stem.data -F time,ip,sym,dso 2>/dev/null > /root/tg-profile/$stem.samples
cp \$(ls -t $DATA/perf-*.map | head -1) /root/tg-profile/$stem.perf.map
cp \$(ls -t $DATA/berberis-costs-*.map | head -1) /root/tg-profile/$stem.costs.map
"
        for ext in stdout samples perf.map costs.map; do
            scp -q "la64-root:/root/tg-profile/$stem.$ext" "$out/"
        done
        chmod 644 "$out/$stem".*
        # Steady state: the two warm iterations reported by the benchmark.
        window=$(awk '/^BENCH_END [12] /{s+=$3} END{print s}' "$out/$stem.stdout")
        python3 "$(dirname "$0")/../../scripts/attribute-berberis-costs.py" \
            --samples "$out/$stem.samples" --cost-map "$out/$stem.costs.map" \
            --perf-map "$out/$stem.perf.map" --window "$window" --output "$out/$stem.json" > "$out/$stem.summary.txt"
    done
done
