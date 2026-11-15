#!/bin/bash
# Measures how a background compiler process placed in different cgroup/scheduling
# configurations affects CPU-bound work in an Android app-like cgroup.
# Workload: awk loops (python3 scales abnormally on this host and is unusable).
set -u
CG=/sys/fs/cgroup/lxc.payload.waydroid
N=${N:-4e7}
REPS=${REPS:-3}
BENCH=$CG/apps/zz_bench
SIM=$CG/system/uid_0/zz_aotsim
IDLE=$CG/zz_aotidle
mkdir -p "$BENCH" "$SIM" "$IDLE"
echo 1 > "$IDLE/cpu.idle"
STOPPED=$(pgrep -f '^/system/bin/berberis_aot_worker' || true)
cleanup() {
    pkill -f 'zz_spin_marker' || true
    [ -n "$STOPPED" ] && kill -CONT $STOPPED 2>/dev/null
    sleep 0.5
    rmdir "$BENCH" "$SIM" "$IDLE" 2>/dev/null
}
trap cleanup EXIT
[ -n "$STOPPED" ] && kill -STOP $STOPPED
spin() { # $1 cgroup, $2 count, $3 mode
    local i
    for i in $(seq "$2"); do
        case $3 in
        nice10) sh -c "echo \$\$ > $1/cgroup.procs; exec nice -n 10 awk 'BEGIN{for(;;)x++}' zz_spin_marker" & ;;
        idle) sh -c "echo \$\$ > $1/cgroup.procs; exec chrt -i 0 awk 'BEGIN{for(;;)x++}' zz_spin_marker" & ;;
        esac
    done
}
measure() { # $1 label, $2 threads
    local r out s e
    for r in $(seq "$REPS"); do
        s=$(date +%s.%N)
        for i in $(seq "$2"); do
            sh -c "echo \$\$ > $BENCH/cgroup.procs; exec awk 'BEGIN{for(i=0;i<$N;i++)s+=i}'" &
        done
        wait $(jobs -p | tail -n "$2")
        e=$(date +%s.%N)
        echo "$1 threads=$2 rep=$r wall=$(echo "$e - $s" | bc)"
    done
}
for threads in ${THREADS:-1 4 8}; do
    for spins in ${SPINS:-1 2}; do
        measure none $threads
        spin "$SIM" $spins nice10; sleep 1; measure current_nice10_x$spins $threads; pkill -f zz_spin_marker; sleep 1
        spin "$SIM" $spins idle; sleep 1; measure task_sched_idle_x$spins $threads; pkill -f zz_spin_marker; sleep 1
        spin "$IDLE" $spins idle; sleep 1; measure root_cpu_idle_x$spins $threads; pkill -f zz_spin_marker; sleep 1
    done
done
