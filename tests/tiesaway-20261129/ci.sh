#!/system/bin/sh
# CallInliningTest alone, in several environments (inside the container).
cd /data/local/tmp
PROD=""
for s in HOME_VALUES HOME_RESIDENCY CALL_RETURN_FREQUENCY DATA_RECOVERY TRIVIAL_PARAMETERS COMPACT_BRANCHES \
         NARROW_RESULTS FP_MEMORY_DIRECT LAZY_FLAGS DEAD_PARAMETERS LAZY_FP_UPPER; do
    PROD="$PROD BERBERIS_TEST_$s=1 BERBERIS_$s=1"
done
NEW="BERBERIS_TEST_PC_RELATIVE_ADDRESSES=1 BERBERIS_PC_RELATIVE_ADDRESSES=1 BERBERIS_NATIVE_TIES_AWAY=1"
for mode in none prod new prodnew; do
    case $mode in
    none) e="X=1" ;;
    prod) e="$PROD" ;;
    new) e="$NEW" ;;
    prodnew) e="$PROD $NEW" ;;
    esac
    for i in 1 2 3; do
        env $e ./berberis-la64-tests-cand --gtest_filter='CallInliningTest.*' > ci-$mode.txt 2>&1
        echo "$mode run $i exit $? $(grep -E '^.  (PASSED|FAILED) ' ci-$mode.txt | grep -v listed | tr '\n' ' ')"
    done
    grep -m3 -iE "abort|check failed|fatal|signal" ci-$mode.txt
done
