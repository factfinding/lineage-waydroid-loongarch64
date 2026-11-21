#!/system/bin/sh
# Expansion breakdown (runs inside the Waydroid container as root).
T=/data/local/tmp/berberis-la64-tests-breakdown
OUT=/data/local/tmp/breakdown
mkdir -p $OUT
YS=$(ls /data/app/*/com.miHoYo.ys.bilibili-*/lib/arm64/libyuanshen.so | head -1)
F='--gtest_filter=CompileTimeBenchmark.*'
BERBERIS_COMPILE_BENCH=/system/lib64/arm64/libc.so BERBERIS_COMPILE_BENCH_AOT=1 \
    $T "$F" > $OUT/libc-aot.txt 2>&1
BERBERIS_COMPILE_BENCH="$YS@/data/local/tmp/hot-windows/genshin-functions.txt" \
    BERBERIS_COMPILE_BENCH_UNITS=1 BERBERIS_COMPILE_BENCH_SAMPLES=1000 \
    $T "$F" > $OUT/genshin-units.txt 2>&1
BERBERIS_COMPILE_BENCH="$YS@/data/local/tmp/hot-windows/com.miHoYo.ys.bilibili-6849bd81d7927229.txt" \
    BERBERIS_COMPILE_BENCH_VARIANTS=1 BERBERIS_COMPILE_BENCH_SAMPLES=2000 \
    $T "$F" > $OUT/genshin-hot.txt 2>&1
echo done
