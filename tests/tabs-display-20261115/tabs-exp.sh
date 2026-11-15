#!/bin/bash
# Tabs display experiment 1 (as noctis, does not touch the running Android):
# a private headless Sway like display.py, wayvnc, and a minimal RFB client
# that requests a few frames. Variant via $1: default | pixman | rendernode.
variant=${1:-default}
export XDG_RUNTIME_DIR=/run/user/1000
D=$(mktemp -d -p $XDG_RUNTIME_DIR tabs-exp-XXXXXX)
cat > $D/sway.conf <<EOF
xwayland disable
output HEADLESS-1 mode 1280x800
output * bg #336699 solid_color
seat seat0 fallback true
exec /usr/bin/printenv WAYLAND_DISPLAY > $D/wayland-name
EOF
: > $D/capture.conf
envs="SWAYSOCK=$D/sway.sock WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1"
case $variant in
  pixman) envs="$envs WLR_RENDERER=pixman" ;;
  rendernode) envs="$envs WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128" ;;
esac
env -u WAYLAND_DISPLAY -u DISPLAY $envs sway -d -c $D/sway.conf > $D/sway.log 2>&1 &
sway_pid=$!
for i in $(seq 1 100); do [ -s $D/wayland-name ] && break; sleep 0.05; done
name=$(cat $D/wayland-name)
echo "variant=$variant display=$name"
WAYLAND_DISPLAY=$name wayvnc --unix-socket --disable-resizing --max-fps=30 --config=$D/capture.conf \
    --socket=$D/control.sock $D/video.sock > $D/wayvnc.log 2>&1 &
vnc_pid=$!
for i in $(seq 1 100); do [ -S $D/video.sock ] && break; sleep 0.05; done
python3 - $D/video.sock <<'PYEOF'
import socket, struct, sys, time
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); s.settimeout(5)
def recv(n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c: raise EOFError
        b += c
    return b
print("server", recv(12))
s.sendall(b"RFB 003.008\n")
n = recv(1)[0]; types = recv(n); print("security types", list(types))
s.sendall(bytes([1])); print("security result", struct.unpack(">I", recv(4))[0])
s.sendall(bytes([1]))
w, h = struct.unpack(">HH", recv(4)); recv(16); nl = struct.unpack(">I", recv(4))[0]; print("size", w, h, recv(nl))
frames = 0
start = time.time()
for i in range(5):
    s.sendall(struct.pack(">BBHHHH", 3, 0 if i == 0 else 1, 0, 0, w, h))
    try:
        t = recv(1)[0]
        if t == 0:
            recv(1); nrect = struct.unpack(">H", recv(2))[0]
            total = 0
            for r in range(nrect):
                x, y, rw, rh, enc = struct.unpack(">HHHHi", recv(12))
                if enc == 0:
                    recv(rw * rh * 4); total += rw * rh
                else:
                    print("encoding", enc); break
            frames += 1
            print("frame", i, "rects", nrect, "pixels", total)
        else:
            print("message type", t)
    except (socket.timeout, EOFError) as e:
        print("no frame", i, type(e).__name__); break
print("frames", frames, "in", round(time.time() - start, 2), "s")
PYEOF
sleep 1
echo "== sway dmabuf/renderer lines"
grep -E "dmabuf|DMA-BUF|DRM FD|renderer|Using|render node|GBM|EGL|egl" $D/sway.log | grep -vE "^\s*$" | head -20
echo "== wayvnc log"
tail -15 $D/wayvnc.log
kill $vnc_pid $sway_pid 2>/dev/null
wait 2>/dev/null
rm -rf $D
