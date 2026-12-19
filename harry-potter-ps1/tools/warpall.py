# Test copy only: visit every level file and keep a RAM copy of each (st/L<l>M<m>.bin).
import os, sys
from warp import warp
maps = [(1,m) for m in range(0,10)] + [(2,m) for m in range(1,10)] + [(3,m) for m in (1,2,3,4,5,8)] + \
       [(4,m) for m in range(1,10)] + [(6,m) for m in range(1,7)] + [(7,m) for m in range(1,5)] + \
       [(8,m) for m in range(1,5)] + [(9,m) for m in range(1,7)]
for i, (l, m) in enumerate(maps):
    out = 'st/L%dM%d.bin' % (l, m)
    if os.path.exists(out): continue
    name, ram = warp(l, m, wait=14)
    ok = name == b'T1L%dM%03d' % (l, m)
    open(out if ok else out + '.bad', 'wb').write(ram)
    print('%d/%d L%dM%d loaded %s %s' % (i + 1, len(maps), l, m, name.decode(), 'ok' if ok else 'WRONG'), flush=True)
