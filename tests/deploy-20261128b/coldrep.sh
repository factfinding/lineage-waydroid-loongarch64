# Cold starts of CallInliningTest.CallerFollowsRewrittenCallee (inside the container).
cd /data/local/tmp
F=--gtest_filter=CallInliningTest.CallerFollowsRewrittenCallee
OLD="BERBERIS_LAZY_FLAGS=0 BERBERIS_DEAD_PARAMETERS=0 BERBERIS_COMPACT_BRANCHES=0 BERBERIS_NARROW_RESULTS=0 BERBERIS_FP_MEMORY_DIRECT=0"
for cfg in "device:" "old-five:$OLD" "no-bg:BERBERIS_BACKGROUND_GEAR_UP=0"; do
    name=${cfg%%:*}; envs=${cfg#*:}
    ok=0; fail=0
    for i in 1 2 3 4 5 6 7 8 9 10; do
        if env $envs ./berberis-la64-tests-lazy $F > /data/local/tmp/coldrep.txt 2>&1; then ok=$((ok+1)); else fail=$((fail+1)); fi
    done
    echo "$name ok=$ok fail=$fail"
done
