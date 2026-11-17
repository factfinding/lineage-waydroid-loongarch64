import sys
pid, addr, size, out = int(sys.argv[1]), int(sys.argv[2], 16), int(sys.argv[3], 16), sys.argv[4]
with open(f'/proc/{pid}/mem', 'rb') as f:
    f.seek(addr)
    open(out, 'wb').write(f.read(size))
