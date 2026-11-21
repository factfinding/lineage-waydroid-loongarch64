#!/system/bin/sh
# Inside the container: version 1 and version 2 AOT compile CPU time of whole
# libraries that version 2 compiles completely (executable segments at most
# 32 MiB), to calibrate the version 2 compile budget.
T=/data/local/tmp/berberis-la64-tests-p13
A=/data/app
LIBS=/system/lib64/arm64/libc.so:/system/lib64/arm64/libcrypto.so
LIBS=$LIBS:$A/~~F3XJy-iKcXprXCmXQtjM1g==/com.hypergryph.arknights-BRDfs-tOjaAGYaNYFDgl_g==/lib/arm64/libunity.so
LIBS=$LIBS:$A/~~KbHjNz616f9NziJcGkf5sw==/com.tencent.mobileqq-smuzXZaEJIup1yFsIPxLWg==/lib/arm64/libv8jni.so
LIBS=$LIBS:$A/~~xf5wvPBa_3DbgDdTRrprYQ==/com.supercell.clashroyale-n-hBnjRIeF8HmQ3VqwNNzw==/lib/arm64/libg.so
LIBS=$LIBS:$A/~~1vs62RnPRdbCb5Q01fOzlg==/com.tencent.tmgp.sgame-W801g0aqgPwIHceupel_4Q==/lib/arm64/libunity.so
BERBERIS_COMPILE_BENCH=$LIBS BERBERIS_COMPILE_BENCH_AOT=1 \
    $T --gtest_filter='CompileTimeBenchmark.*' > /data/local/tmp/calib-bench.txt 2>&1
echo done
