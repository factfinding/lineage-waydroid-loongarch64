#!/system/bin/sh
# Inside the container, with the fixed test binary: libthemis.so compiles as a
# version 2 artifact; libijkffext.so's function units emit the same code
# (hashes as before the fix: top1 dd0b1bf49281884f, next39 f3a98ca6cbe3258f,
# rest 4de50059fe4ae237) in less time; the whole libijkffext.so artifact.
T=/data/local/tmp/berberis-la64-tests-aotfail
D=/data/local/tmp
THEMIS=$(ls /data/app/*/com.miHoYo.ys.bilibili-*/lib/arm64/libthemis.so)
IJK=$(ls /data/app/*/tv.danmaku.bili-*/lib/arm64/libijkffext.so)
{
    echo "== tests"
    $T --gtest_filter='*FunctionUnit*:UnifiedNative*:MappedAot*:AotProfile*:AotBackground*' 2>&1 |
        grep -E '^\[  (PASSED|FAILED) |tests ran'
    for list in ijk-top1 ijk-next39 ijk-rest; do
        echo "== $list"
        BERBERIS_COMPILE_BENCH=$IJK@$D/$list.txt BERBERIS_COMPILE_BENCH_UNITS=1 \
            BERBERIS_COMPILE_BENCH_SAMPLES=5000 BERBERIS_COMPILE_BENCH_VARIANTS=1 \
            $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 | grep '"mode":"units"' |
            sed -e 's/.*"units":\([0-9]*\).*"spills":\([0-9]*\),"cpu_ms":\([0-9.]*\),"decode_ms":[0-9.]*,"allocate_ms":\([0-9.]*\),"emit_ms":\([0-9.]*\).*"hash":"\([0-9a-f]*\)".*/units \1 spills \2 cpu_ms \3 allocate_ms \4 emit_ms \5 hash \6/'
    done
    for lib in $THEMIS $IJK; do
        echo "== aot v2 $lib"
        BERBERIS_COMPILE_BENCH=$lib BERBERIS_COMPILE_BENCH_AOT=2 \
            $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 | grep -E '"mode":"aot"|CHECK|Abort' | head -3
    done
} > $D/aotfail-verify.txt 2>&1
echo done
