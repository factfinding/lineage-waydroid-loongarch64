#!/bin/bash
# Measure CPU time and peak memory of a full system-profile AOT compile for the
# two sources that hit the 300 s budget (runs as root on the device host; the
# compile runs inside the container under SCHED_IDLE, without RLIMIT_CPU).
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
D=/data/local/tmp/aot-measure
ROVIO=$(ls -d /home/noctis/.local/share/waydroid/data/app/*/com.rovio.baba-*/lib/arm64/libil2cpp.so | sed 's#^/home/noctis/.local/share/waydroid/data#/data#')
CHROME=/data/user/0/com.android.chrome/cache/berberis_extract/libchrome.so
cat > /home/noctis/.local/share/waydroid/data/local/tmp/aot-measure.sh <<EOF
#!/system/bin/sh
D=$D
rm -rf \$D; mkdir -p \$D; cd \$D
cp $CHROME \$D/libchrome.so
for src in $ROVIO \$D/libchrome.so; do
    name=\$(basename \$(dirname \$(dirname \$(dirname \$src))))_\$(basename \$src)
    mkdir -m 700 \$D/store-\$name
    echo "== \$src \$(stat -c %s \$src) bytes, start \$(date +%T)"
    toybox time -v chrt -i 0 /system/bin/berberis_aot compile \$src \$D/store-\$name --flags=432345163721867135 > \$D/\$name.out 2>&1
    echo "exit \$? end \$(date +%T)"
    tail -25 \$D/\$name.out
    ls -l \$D/store-\$name | tail -3
done
echo ALLDONE
EOF
chmod 755 /home/noctis/.local/share/waydroid/data/local/tmp/aot-measure.sh
$LXC /system/bin/toybox time -v true 2>&1 | head -3
$LXC /system/bin/sh -c "nohup /data/local/tmp/aot-measure.sh > /data/local/tmp/aot-measure.log 2>&1 &"
sleep 3
$LXC /system/bin/sh -c "cat /data/local/tmp/aot-measure.log; ps -A | grep berberis_aot"
