#!/bin/bash
# Experiment (not committed): unread_destination with and without breaking
# the false dependence of lazy scalar results on their register (VXOR first).
cd ~/aosp-la64
L=logs/zeroupper-20261129/exp
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
C="unread:$P,BERBERIS_UNREAD_DESTINATION=1 ubreak:$P,BERBERIS_UNREAD_DESTINATION=1,BERBERIS_EXPERIMENT_BREAK_DEP=1"
LIB=$L/lib.so NAME=zeroupper-exp CASES="lu sor fft sparse ControlLoops-dbl ControlLoops-flt IndirectAddressing-flt Reductions-flt" CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/zeroupper-exp/bench-$b fj-unread | tee $L/kernels-$b.txt
done
echo done
