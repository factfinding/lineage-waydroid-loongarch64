#!/bin/bash
# Experiment 3, user part (noctis): Waydroid inside a private headless Sway.
export XDG_RUNTIME_DIR=/run/user/1000
NORMAL="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
OUT=/home/noctis/tabs-exp3
rm -rf $OUT; mkdir -p $OUT
D=$(mktemp -d -p $XDG_RUNTIME_DIR tabs-exp-XXXXXX)
env $NORMAL timeout 60 waydroid session stop; sleep 3
cat > $D/sway.conf <<EOF
xwayland disable
output HEADLESS-1 mode 1280x800
output * bg #336699 solid_color
seat seat0 fallback true
for_window [all] floating enable, border none, resize set width 1280 px height 800 px, move position 0 px 0 px
exec /usr/bin/printenv WAYLAND_DISPLAY > $D/wayland-name
EOF
: > $D/capture.conf
env -u WAYLAND_DISPLAY -u DISPLAY SWAYSOCK=$D/sway.sock WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 \
    WLR_LIBINPUT_NO_DEVICES=1 WAYLAND_DEBUG=server sway -d -c $D/sway.conf > $OUT/sway.log 2>&1 &
for i in $(seq 1 100); do [ -s $D/wayland-name ] && break; sleep 0.05; done
name=$(cat $D/wayland-name)
WAYLAND_DISPLAY=$name wayvnc --unix-socket --disable-resizing --max-fps=30 --config=$D/capture.conf \
    --socket=$D/control.sock $D/video.sock > $OUT/wayvnc.log 2>&1 &
env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=$name DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
    setsid nohup waydroid show-full-ui > $OUT/waydroid.log 2>&1 < /dev/null &
echo "$D" > $OUT/dir
echo "started on $name"
