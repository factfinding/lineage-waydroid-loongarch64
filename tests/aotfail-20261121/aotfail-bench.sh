#!/system/bin/sh
# Inside the container: version 2 AOT compiles of the two libraries whose
# system jobs failed after the 2026-11-21 deploy, without the broker's CPU
# budget. libthemis.so aborted (assembler CHECK), libijkffext.so ran out of
# its 300 s budget. Output: /data/local/tmp/aotfail-bench.txt
T=/data/local/tmp/berberis-la64-tests-overlay
A=/data/app
THEMIS=$(ls $A/*/com.miHoYo.ys.bilibili-*/lib/arm64/libthemis.so)
IJK=$(ls $A/*/tv.danmaku.bili-*/lib/arm64/libijkffext.so)
{
    echo "== $THEMIS"
    BERBERIS_COMPILE_BENCH=$THEMIS BERBERIS_COMPILE_BENCH_AOT=2 \
        $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 | grep -E '"mode":"aot"|CHECK|Abort|OK|FAILED' | head -5
    echo "== $IJK"
    start=$(date +%s)
    BERBERIS_COMPILE_BENCH=$IJK BERBERIS_COMPILE_BENCH_AOT=2 \
        $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 | grep -E '"mode":"aot"|CHECK|Abort|OK|FAILED' | head -5
    echo "wall $(( $(date +%s) - start )) s"
} > /data/local/tmp/aotfail-bench.txt 2>&1
echo done
