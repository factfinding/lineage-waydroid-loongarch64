#!/system/bin/sh
# Inside the container: function-level unit compile time of libijkffext.so by
# group (the largest function, the next 39, the rest), production allocator.
T=/data/local/tmp/berberis-la64-tests-overlay
D=/data/local/tmp
L=$(ls /data/app/*/tv.danmaku.bili-*/lib/arm64/libijkffext.so)
head -1 $D/ijk-top40.txt > $D/ijk-top1.txt
tail -n +2 $D/ijk-top40.txt > $D/ijk-next39.txt
for list in ijk-top1 ijk-next39 ijk-rest; do
    echo "== $list ($(wc -l < $D/$list.txt) functions)"
    start=$(date +%s)
    BERBERIS_COMPILE_BENCH=$L@$D/$list.txt BERBERIS_COMPILE_BENCH_UNITS=1 \
        BERBERIS_COMPILE_BENCH_SAMPLES=5000 BERBERIS_COMPILE_BENCH_VARIANTS=1 \
        $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 |
        grep -v '"mode":"units-code"' | grep -E 'units|cpu|max|OK|FAILED|CHECK' | head -6
    echo "wall $(( $(date +%s) - start )) s"
done > $D/ijk-units.txt 2>&1
echo done
