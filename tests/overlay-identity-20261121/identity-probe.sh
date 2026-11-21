#!/bin/sh
# On the device host as root: which guest sources pass TryMappedAot's identity
# check with the given library. In private-store mode a source that passes it
# and has no artifact makes the consumer connect to <store>/socket (no service
# listens, so every attempt fails harmlessly); a source that fails the check
# never gets there. Counts, per source, the connects that follow its open.
# usage: identity-probe.sh [LD_LIBRARY_PATH inside the container]
set -e
H=/home/noctis/.local/share/waydroid/data/local/tmp
rm -rf $H/aot-identity-probe
mkdir -m 700 $H/aot-identity-probe
LIB=${1:+LD_LIBRARY_PATH=$1}
strace -f -e trace=openat,connect -o /root/identity-probe.strace \
    lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env $LIB \
    BERBERIS_AOT_DIR=/data/local/tmp/aot-identity-probe BERBERIS_CODE_CACHE=0 \
    /system/bin/berberis_program_runner_arm64 /data/local/tmp/libc_workout 300 > /dev/null
awk '/openat\(AT_FDCWD, "\/(system|data|apex)[^"]*", O_RDONLY\|O_NONBLOCK\|O_NOFOLLOW/ {
         split($0, a, "\""); last = a[2]; opens[last]++ }
     /connect\(.*aot-identity-probe/ { connects[last]++ }
     END { for (s in opens) printf "%-50s opens %6d connects %4d\n", s, opens[s], connects[s] + 0 }' \
    /root/identity-probe.strace | sort
rm -rf $H/aot-identity-probe
