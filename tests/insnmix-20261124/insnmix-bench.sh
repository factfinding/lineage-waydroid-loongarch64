#!/bin/bash
# Instruction-class microbenchmarks (insnmix_driver.c): native, JIT hot
# regions (fj-prod) and AOT function units (fa-prod), both with the switches
# persisted on the device. BUILDS (default vector), ROUNDS (default 3),
# NAME (output directory, default baseline), LIB (candidate library, default
# the current build), CASES (default every mix- case). Runs on the dev box
# from ~/aosp-la64 only while the device is idle; the deployed library,
# broker and store are not touched.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/p14-20261121
L=logs/insnmix-20261124/${NAME:-baseline}
CONFIGS=${CONFIGS:-"prod:BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"}
BUILDS=${BUILDS:-vector}
CASES=${CASES:-$(python3 -c "import runpy; print(' '.join(k for k in runpy.run_path('lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py')['CASES'] if k.startswith('mix-')))")}
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
running() {
    ssh la64-root "$LXC /system/bin/berberis_aot ctl status" |
        python3 -c "import json,sys; print(len(json.load(sys.stdin)['aot']['running']))"
}
for i in $(seq 1 120); do
    [ "$(running)" = 0 ] && break
    sleep 30
done
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
lib=${LIB:-lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so}
cp $lib $L/libberberis_arm64.so
echo "candidate $(sha256sum $L/libberberis_arm64.so | cut -c1-8) configs: $CONFIGS"
scp -q $L/libberberis_arm64.so la64-root:/root/tg-dr.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-dr && cat > /data/local/tmp/tg-dr/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-dr/libberberis_arm64.so' < /root/tg-dr.so && rm /root/tg-dr.so"
# Brokers compile with the fa variant's code generation environment plus
# their configuration's settings; variants.json gives each configuration's
# consumers the same settings.
python3 - $B "$CONFIGS" $L <<'EOF'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
# The switches persisted on the device on 2026-11-22 are pinned off unless a
# configuration sets them (a later NAME=VALUE wins), so "base" stays the
# configuration of the earlier rounds; berberis.data_recovery is on in fa.
pinned = ['BERBERIS_HOME_VALUES=0', 'BERBERIS_HOME_RESIDENCY=0',
          'BERBERIS_CALL_RETURN_FREQUENCY=0']
base = pinned + m['VARIANTS']['fa'][1]
with open(sys.argv[3] + '/p14-env.txt', 'w') as f:
    for e in m['ENV'] + base:
        if not e.startswith(('LD_LIBRARY_PATH=', 'BERBERIS_AOT_SYSTEM_SOCKET=')):
            print(e, file=f)
consumer = [e for e in base if not e.startswith('BERBERIS_AOT_SYSTEM_SOCKET=')]
variants, names = {}, []
for config in sys.argv[2].split():
    tag, _, extra = config.partition(':')
    extra = [e for e in extra.split(',') if e]
    suffix = '' if tag == 'base' else '-' + tag
    variants['fj' + suffix] = ['aarch64', consumer + extra +
                               ['BERBERIS_AOT_SYSTEM_SOCKET=/data/local/tmp/p14-aot-none/sock']]
    variants['fa' + suffix] = ['aarch64', consumer + extra +
                               [f'BERBERIS_AOT_SYSTEM_SOCKET=/data/local/tmp/p14-aot-{tag}/sock']]
    names += ['fj' + suffix, 'fa' + suffix]
json.dump(variants, open(sys.argv[3] + '/variants.json', 'w'), indent=1)
open(sys.argv[3] + '/variant-names.txt', 'w').write(' '.join(names) + '\n')
EOF
scp -q $L/p14-env.txt la64-root:/root/p14-env.txt
scp -q $T/p14-broker.py la64-root:/root/p14-broker.py
for b in $BUILDS; do
    dir=/data/app/p14-bench/$b
    tar -cf $L/stage-$b.tar -C benchmark-workspace/build-$b $(python3 -c "
import json; b = json.load(open('benchmark-workspace/build-$b/build.json'))
print(' '.join(a + '/bin/' + n for a, n in (k.split('/') for k in b['binaries'])))")
    ssh la64-root "$LXC /system/bin/sh -c 'rm -rf $dir && mkdir -p $dir && tar -xf - -C $dir && for a in aarch64 loongarch64; do mv $dir/\$a/bin/* $dir/\$a/ && rmdir $dir/\$a/bin; done && chmod -R a+rX,go-w /data/app/p14-bench'" < $L/stage-$b.tar
done
ssh la64-root "python3 /root/p14-broker.py stop"
for config in $CONFIGS; do
    tag=${config%%:*}
    extra=$(echo "${config#$tag}" | sed 's/^://; s/,/ /g')
    ssh la64-root "python3 /root/p14-broker.py start $tag $extra" > $L/broker-$tag.txt 2>&1
    echo "broker $tag exit=$? $(tail -1 $L/broker-$tag.txt)"
done
# Each fa variant must run from function units: one run with AOT
# diagnostics per configuration.
for v in $(cat $L/variant-names.txt); do
    case $v in fa*) ;; *) continue ;; esac
    env=$(python3 -c "import json,sys; print(' '.join(json.load(open('$L/variants.json'))['$v'][1]))")
    ssh la64-root "$LXC /system/bin/env $(tr '\n' ' ' < $L/p14-env.txt) $env BERBERIS_AOT_DIAGNOSTICS=1 /system/bin/berberis_program_runner_arm64 /data/app/p14-bench/${BUILDS%% *}/aarch64/insnmix call 0.1" > $L/diag-$v.txt 2>&1
    echo "$v: $(grep -c 'berberis-aot: hit=' $L/diag-$v.txt) hit lines"
done
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for b in $BUILDS; do
    python3 $B --build benchmark-workspace/build-$b --output $L/bench-$b --rounds ${ROUNDS:-3} \
        --perf-stat --cpu-mask 5 --remote-directory /data/app/p14-bench/$b \
        --extra-variants $L/variants.json --cases $CASES --variants native $(cat $L/variant-names.txt) \
        > $L/bench-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-$b fj-prod > $L/bench-$b-summary.txt 2>&1
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
ssh la64-root "python3 /root/p14-broker.py stop"
for b in $BUILDS; do cat $L/bench-$b-summary.txt; done
echo done
