#!/bin/bash
# On the host as root: click at screen pixel X Y of a test VM (usb tablet,
# absolute axes 0..32767), then wait and take a screenshot.
#   click.sh X Y OUT.png [WIDTH HEIGHT]
set -eu
x=$1 y=$2 out=$3 w=${4:-1280} h=${5:-800}
name=${VM_NAME:-aosc-desktop-test}
ax=$(( x * 32767 / (w - 1) )) ay=$(( y * 32767 / (h - 1) ))
send() { virsh -c qemu:///system qemu-monitor-command "$name" "$1" > /dev/null; }
send '{"execute":"input-send-event","arguments":{"events":[{"type":"abs","data":{"axis":"x","value":'$ax'}},{"type":"abs","data":{"axis":"y","value":'$ay'}}]}}'
sleep 0.3
send '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":true,"button":"left"}}]}}'
sleep 0.1
send '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":false,"button":"left"}}]}}'
sleep ${CLICK_WAIT:-3}
VM_NAME=$name bash "$(dirname "$0")/vm.sh" screenshot "$out"
