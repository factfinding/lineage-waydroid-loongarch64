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
