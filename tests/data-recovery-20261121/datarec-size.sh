#!/system/bin/sh
# Inside the container, with the candidate test binary: code size of
# berberis.data_recovery (BERBERIS_DATA_RECOVERY=1, read by
# SystemCompileParams like a system worker) against cold recovery stubs.
#  - version 2 AOT artifacts of three complete-compile Genshin libraries;
#  - Genshin gear-up windows (the list exported from its JIT cache on
#    2026-11-21), compiled like hot regions.
# Output: /data/local/tmp/data-recovery/size.txt
T=/data/local/tmp/berberis-la64-tests-datarec
D=/data/local/tmp/data-recovery
mkdir -p $D
APP=$(ls -d /data/app/*/com.miHoYo.ys.bilibili-*)
HOT=/data/local/tmp/hot-windows/com.miHoYo.ys.bilibili-6849bd81d7927229.txt
bench() {
    $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 |
        grep -E '"mode":|CHECK|Abort' | head -40| head -40
}
{
    for lib in libgmesdk.so libMmoron.so libcrypto.1.1.so; do
        for on in 0 1; do
            echo "== $lib data_recovery=$on"
            BERBERIS_DATA_RECOVERY=$on BERBERIS_COMPILE_BENCH=$APP/lib/arm64/$lib \
                BERBERIS_COMPILE_BENCH_AOT=2 BERBERIS_COMPILE_BENCH_THREADS=4 bench
        done
    done
    if [ -n "$HOT" ]; then
        for on in 0 1; do
            echo "== hot windows data_recovery=$on ($HOT)"
            BERBERIS_DATA_RECOVERY=$on BERBERIS_COMPILE_BENCH=$APP/lib/arm64/libyuanshen.so@$HOT \
                BERBERIS_COMPILE_BENCH_SAMPLES=2000 BERBERIS_COMPILE_BENCH_VARIANTS=1 bench
        done
    fi
} > $D/size.txt 2>&1
echo done
