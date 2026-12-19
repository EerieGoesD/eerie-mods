# Split POTTER.DAT into its files using POTTER.DIR (count, then 12-byte name, size, byte offset).
import sys, os, struct
dirp, datp, out = sys.argv[1:4]
d = open(dirp, 'rb').read()
n = struct.unpack_from('<I', d, 0)[0]
os.makedirs(out, exist_ok=True)
dat = open(datp, 'rb')
for i in range(n):
    e = d[4 + i * 20: 24 + i * 20]
    name = e[:12].split(b'\0')[0].decode()
    size, off = struct.unpack_from('<II', e, 12)
    dat.seek(off)
    open(os.path.join(out, name), 'wb').write(dat.read(size))
print(n, 'files')
