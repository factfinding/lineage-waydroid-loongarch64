#!/bin/bash
# On the device as root, read-only: the threads of every Waydroid app zygote
# (cmdline ending in _zygote, e.g. com.android.chrome_zygote) and of the
# system zygotes for comparison: name, state and where each one waits.
set -u
for d in /proc/[0-9]*; do
    c=$(tr '\0' ' ' < $d/cmdline 2>/dev/null)
    case "$c" in
    *_zygote\ *|zygote64\ *|webview_zygote\ *) ;;
    *) continue ;;
    esac
    p=${d#/proc/}
    echo "== host $p ct $(awk '/^NSpid/ {print $NF}' $d/status) uid $(awk '/^Uid/ {print $2}' $d/status) $(echo $c | cut -c1-60) threads $(ls $d/task | wc -l)"
    for t in $d/task/*; do
        printf '  %-8s %-16s %s %s\n' "${t##*/}" "$(cat $t/comm 2>/dev/null)" \
            "$(awk '{print $3}' $t/stat 2>/dev/null)" "$(cat $t/wchan 2>/dev/null)"
    done | head -40
done
