"""Version 1 and version 2 AOT compile CPU time from calib-bench.txt.

usage: python3 summarize_calib.py calib-bench.txt
Executable segment sizes were read with exec_size.py on the device.
"""
import json
import sys

EXEC = {  # bytes of PF_X PT_LOAD segments
    'libc.so': 558800,
    'libcrypto.so': 1036720,
    'arknights/libunity.so': 19605860,
    'mobileqq/libv8jni.so': 23695168,
    'clashroyale/libg.so': 26980116,
    'sgame/libunity.so': 24576304,
}
MiB = 1 << 20


def short(path):
    if path.startswith('/system/'):
        return path.rsplit('/', 1)[1]
    package = path.split('/')[4].split('-')[0].rsplit('.', 1)[1]
    return package + '/' + path.rsplit('/', 1)[1]


rows = {}
for line in open(sys.argv[1], encoding='utf-8'):
    if not line.startswith('{'):
        continue
    r = json.loads(line)
    if r.get('mode') != 'aot':
        continue
    rows.setdefault(short(r['file']), {})[r['version']] = r

print('%-24s %8s %8s %8s %9s %9s %10s %10s' %
      ('library', 'exec MiB', 'v1 cpu', 'v2 cpu', 'v2 guest', 'v2 units',
       's/MiB exec', 's/MiB func'))
for name, v in rows.items():
    v1, v2 = v.get(1), v.get(2)
    exec_bytes = EXEC.get(name)
    guest = v2['guest_bytes'] / MiB
    print('%-24s %8s %8.1f %8.1f %9.2f %9d %10s %10.1f' % (
        name, '%.1f' % (exec_bytes / MiB) if exec_bytes else '-', v1['cpu_s'],
        v2['cpu_s'], guest, v2['units'],
        '%.1f' % (v2['cpu_s'] / (exec_bytes / MiB)) if exec_bytes else '-',
        v2['cpu_s'] / guest))
