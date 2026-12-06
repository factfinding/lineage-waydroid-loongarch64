#!/bin/bash
# On the device as root: run waydroid_dmabuf_import_probe in the container.
# It opens its own Wayland connection to KWin and imports minigbm buffers with
# zwp_linux_buffer_params_v1.create, so a rejected import is only an event.
set -u
P=/var/lib/waydroid/lxc
D=/root/yuv-dmabuf-20261206
R=/data/local/tmp/yuv-dmabuf-20261206
a() {
    timeout 60 lxc-attach -P $P -n waydroid --clear-env \
        -v PATH=/system/bin:/system/xbin -v XDG_RUNTIME_DIR=/run/xdg -v WAYLAND_DISPLAY=wayland-0 -- "$@"
}
state=$(lxc-info -P $P -n waydroid -sH)
echo "container: $state"
if [ "$state" = FROZEN ]; then waydroid container unfreeze; fi
[ "$(lxc-info -P $P -n waydroid -sH)" = RUNNING ] || exit 1
sha256sum $D/waydroid_dmabuf_import_probe
a mkdir -p $R
a sh -c "cat > $R/probe && chmod 755 $R/probe" < $D/waydroid_dmabuf_import_probe
a $R/probe
echo "probe exit=$?"
