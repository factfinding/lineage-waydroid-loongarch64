#!/bin/bash
# On the dev box: clicks X,Y in the Debian test VM, waits WAIT seconds and
# copies the screenshot to logs/release-v0.3.0/debian-NAME.png.
# d8-click.sh X Y NAME [WAIT=2]; X Y = "-" only takes the screenshot;
# with SCROLL=N it scrolls N wheel steps at X,Y instead of clicking.
set -u
x=$1 y=$2 name=$3 wait=${4:-2}
logs=$HOME/aosp-la64/logs/release-v0.3.0
dir=/data/libvirt/install/debian-loong64-test
host() { ssh la64-root "cd /data/libvirt/install/aosc-desktop-test && VM_DIR=$dir VM_NAME=debian-loong64-test $*"; }
if [ -n "${SCROLL:-}" ]; then
    host "bash scroll.sh $x $y $SCROLL $dir/$name.png" > /dev/null 2>&1
elif [ "$x" = - ]; then
    host "bash vm.sh screenshot $dir/$name.png" > /dev/null 2>&1
else
    host "CLICK_WAIT=$wait bash click.sh $x $y $dir/$name.png" > /dev/null 2>&1
fi
scp -q "la64-root:$dir/$name.png" "$logs/debian-$name.png" && echo "$logs/debian-$name.png"
