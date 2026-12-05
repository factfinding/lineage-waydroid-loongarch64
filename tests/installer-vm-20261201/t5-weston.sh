#!/bin/bash
# In the VM as root: nested Weston crash check for the desktop user's X11
# session (Weston 16 x11 backend, pixman, as waydroid-desktop starts it).
#   t5-weston.sh stop-android      stop the Android session as the user
#   t5-weston.sh start IDLE        start weston --idle-time=IDLE as a user unit
#   t5-weston.sh check IDLE        is it alive, its log, the newest coredump
set -u
user=tester
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=()
while IFS= read -r line; do envs+=(--setenv="$line"); done < <(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|XAUTHORITY|XDG_SESSION_TYPE|XDG_RUNTIME_DIR)=')
case "$1" in
stop-android)
    plain=$(tr '\0' '\n' < /proc/$pid/environ | grep -E '^(DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS)=' | tr '\n' ' ')
    su - "$user" -c "env $plain waydroid session stop" 2>&1 | tail -3
    for i in $(seq 1 30); do
        waydroid status 2>/dev/null | grep -q 'Session:.*STOPPED' && break
        sleep 2
    done
    waydroid status 2>&1 | head -2
    ;;
start)
    idle=$2
    systemctl --user -M "$user@.host" stop "wtest-$idle.service" 2>/dev/null
    systemctl --user -M "$user@.host" reset-failed "wtest-$idle.service" 2>/dev/null
    systemd-run --user -M "$user@.host" --unit="wtest-$idle" "${envs[@]}" \
        /usr/bin/weston --backend=x11 --renderer=pixman --socket="wtest-$idle" \
        --width=1280 --height=800 --idle-time="$idle" 2>&1
    sleep 3
    pgrep -u "$user" -af "weston .*wtest-$idle" | cut -c1-140
    ;;
check)
    idle=$2
    echo "alive: $(pgrep -u "$user" -f "weston .*wtest-$idle" | head -1)"
    systemctl --user -M "$user@.host" status "wtest-$idle.service" --no-pager 2>&1 | sed -n '1,4p'
    journalctl --user -M "$user@.host" -u "wtest-$idle.service" --no-pager 2>/dev/null |
        grep -E 'sleep|wake|DPMS|Segmentation|dumped|signal' | tail -6
    coredumpctl list --no-pager 2>/dev/null | tail -2
    systemctl --user -M "$user@.host" stop "wtest-$idle.service" 2>/dev/null
    ;;
esac
