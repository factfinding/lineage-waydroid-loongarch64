#!/bin/bash
# On the host as root: scroll a test VM's screen at pixel X Y by N wheel
# steps (positive = down), then screenshot.   scroll.sh X Y N OUT.png
set -eu
x=$1 y=$2 n=$3 out=$4
name=${VM_NAME:-aosc-desktop-test}
ax=$(( x * 32767 / 1279 )) ay=$(( y * 32767 / 799 ))
send() { virsh -c qemu:///system qemu-monitor-command "$name" "$1" > /dev/null; }
send '{"execute":"input-send-event","arguments":{"events":[{"type":"abs","data":{"axis":"x","value":'$ax'}},{"type":"abs","data":{"axis":"y","value":'$ay'}}]}}'
button=wheel-down; [ "$n" -lt 0 ] && { button=wheel-up; n=$(( -n )); }
for i in $(seq 1 $n); do
    send '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":true,"button":"'$button'"}}]}}'
    send '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":false,"button":"'$button'"}}]}}'
    sleep 0.1
done
sleep 1.5
VM_NAME=$name bash "$(dirname "$0")/vm.sh" screenshot "$out"
