#!/bin/bash
# Tabs display experiment 2 (as noctis): run the Waydroid session inside a
# private headless Sway (as the desktop app's tab mode does), log the Wayland
# protocol on the Sway side, request frames, then restore the normal session.
export XDG_RUNTIME_DIR=/run/user/1000
NORMAL="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
variant=${1:-default}
D=$(mktemp -d -p $XDG_RUNTIME_DIR tabs-exp-XXXXXX)
OUT=/home/noctis/tabs-exp2-$variant
rm -rf $OUT; mkdir -p $OUT
waydroid status | head -2
env $NORMAL waydroid session stop; sleep 3
cat > $D/sway.conf <<EOF
xwayland disable
output HEADLESS-1 mode 1280x800
output * bg #336699 solid_color
seat seat0 fallback true
for_window [all] floating enable, border none, resize set width 1280 px height 800 px, move position 0 px 0 px
exec /usr/bin/printenv WAYLAND_DISPLAY > $D/wayland-name
EOF
: > $D/capture.conf
envs="SWAYSOCK=$D/sway.sock WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1 WAYLAND_DEBUG=server"
case $variant in
  rendernode) envs="$envs WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128" ;;
  vulkan) envs="$envs WLR_RENDERER=vulkan" ;;
esac
env -u WAYLAND_DISPLAY -u DISPLAY $envs sway -d -c $D/sway.conf > $OUT/sway.log 2>&1 &
sway_pid=$!
for i in $(seq 1 100); do [ -s $D/wayland-name ] && break; sleep 0.05; done
name=$(cat $D/wayland-name)
WAYLAND_DISPLAY=$name wayvnc --unix-socket --disable-resizing --max-fps=30 --config=$D/capture.conf \
    --socket=$D/control.sock $D/video.sock > $OUT/wayvnc.log 2>&1 &
vnc_pid=$!
echo "test display $name"
env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=$name DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
    nohup waydroid show-full-ui > $OUT/waydroid.log 2>&1 < /dev/null &
for i in $(seq 1 40); do
    sleep 3
    [ "$(waydroid prop get sys.boot_completed 2>/dev/null)" = 1 ] && { echo "booted after $((i*3)) s"; break; }
done
sleep 15
python3 /home/noctis/rfb-frames.py $D/video.sock > $OUT/rfb.txt 2>&1
cat $OUT/rfb.txt | tail -4
echo "== import failures: $(grep -c 'Failed to import DMA-BUF' $OUT/sway.log)"
echo "== linux-dmabuf requests"
grep -E "zwp_linux_buffer_params_v1#[0-9]+\.(add|create|create_immed)\(|zwp_linux_buffer_params_v1#[0-9]+\.failed|wl_shm#[0-9]+\.create_pool|wl_shm_pool#[0-9]+\.create_buffer" $OUT/sway.log | sed -E 's/^\[[0-9. ]+\]//' | sort | uniq -c | sort -rn | head -12
echo "== feedback / formats advertised (first lines)"
grep -E "zwp_linux_dmabuf_v1#[0-9]+\.(format|modifier)|zwp_linux_dmabuf_feedback_v1" $OUT/sway.log | head -5
echo "== clients"
grep -E "New client|client .* (connected|disconnected)" $OUT/sway.log | head
# Restore the normal session in the user's desktop.
env $NORMAL waydroid session stop; sleep 3
kill $vnc_pid $sway_pid 2>/dev/null; wait 2>/dev/null
rm -rf $D
env $NORMAL nohup waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &
for i in $(seq 1 40); do
    sleep 3
    [ "$(waydroid prop get sys.boot_completed 2>/dev/null)" = 1 ] && { echo "normal session booted after $((i*3)) s"; break; }
done
waydroid status | head -2
gzip -f $OUT/sway.log
ls -la $OUT
