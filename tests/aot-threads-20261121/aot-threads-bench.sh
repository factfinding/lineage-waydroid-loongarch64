#!/system/bin/sh
# Inside the container, with the candidate test binary (Berberis with
# berberis.aot_compile_threads): version 2 artifacts of complete-compile
# Genshin libraries, built like a system worker (SystemCompileParams, no entry,
# complete below 32 MiB of code), kept for comparison with the system store's
# artifacts (library 409f6691, sequential compile). libgmesdk.so is also built
# with 1 and 2 threads: wall and process CPU time, and byte equality.
# Output: /data/local/tmp/aot-threads/bench.txt and the artifacts beside it.
T=/data/local/tmp/berberis-la64-tests-threads
D=/data/local/tmp/aot-threads
mkdir -p $D
run() {
    BERBERIS_COMPILE_BENCH=$1 BERBERIS_COMPILE_BENCH_AOT=2 BERBERIS_COMPILE_BENCH_THREADS=$2 \
        $T --gtest_filter='CompileTimeBenchmark.*' 2>&1 | grep -E '"mode":"aot"|CHECK|Abort' | head -3
}
{
    for lib in libgmesdk.so libMmoron.so libcrypto.1.1.so; do
        path=$(ls /data/app/*/com.miHoYo.ys.bilibili-*/lib/arm64/$lib)
        echo "== $lib threads 4"
        run $path 4
        cp /data/local/tmp/aot-bench-v2.aot $D/$lib-t4.aot
    done
    path=$(ls /data/app/*/com.miHoYo.ys.bilibili-*/lib/arm64/libgmesdk.so)
    for threads in 2 1; do
        echo "== libgmesdk.so threads $threads"
        run $path $threads
        cp /data/local/tmp/aot-bench-v2.aot $D/libgmesdk.so-t$threads.aot
    done
    for threads in 2 1; do
        if cmp -s $D/libgmesdk.so-t4.aot $D/libgmesdk.so-t$threads.aot; then
            echo "libgmesdk.so: 4 and $threads threads identical"
        else
            echo "libgmesdk.so: 4 and $threads threads DIFFER"
        fi
    done
} > $D/bench.txt 2>&1
echo done
