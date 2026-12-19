# Extract every file from a PS1 MODE2/2352 .bin (ISO9660) into an output folder.
import sys, os, struct
binp, out = sys.argv[1], sys.argv[2]
f = open(binp, 'rb')
def sec(lba):
    f.seek(lba * 2352)
    raw = f.read(2352)
    return raw[24:24 + 2048]
pvd = sec(16)
assert pvd[1:6] == b'CD001'
root = pvd[156:156 + 34]
def walk(lba, size, path):
    data = b''.join(sec(lba + i) for i in range((size + 2047) // 2048))
    p = 0
    while p < len(data):
        l = data[p]
        if l == 0:
            p = (p // 2048 + 1) * 2048
            continue
        rec = data[p:p + l]
        elba = struct.unpack_from('<I', rec, 2)[0]
        esize = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        nl = rec[32]
        name = rec[33:33 + nl]
        p += l
        if name in (b'\x00', b'\x01'):
            continue
        name = name.decode('ascii', 'replace').split(';')[0]
        full = os.path.join(path, name)
        if flags & 2:
            os.makedirs(full, exist_ok=True)
            walk(elba, esize, full)
        else:
            with open(full, 'wb') as o:
                left = esize
                i = 0
                while left > 0:
                    chunk = sec(elba + i)[:min(2048, left)]
                    o.write(chunk); left -= len(chunk); i += 1
            print('%8d %8d %s' % (elba, esize, full))
os.makedirs(out, exist_ok=True)
walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], out)
