import struct, sys
for path in sys.argv[1:]:
    d = open(path, 'rb').read()
    phoff, = struct.unpack_from('<Q', d, 0x20); phnum, = struct.unpack_from('<H', d, 0x38)
    ex = 0
    for i in range(phnum):
        t, fl, off, va, pa, fs = struct.unpack_from('<IIQQQQ', d, phoff + i * 56)
        if t == 1 and fl & 1: ex += fs
    print(f'{path}: file {len(d)} exec {ex}')
