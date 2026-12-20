# Test copy only: load an area fresh for each spot, put Harry on it, dump his object and the globals.
import sys, time, struct, subprocess, pickle
from gdb import GDB
from alloclog import run
u = open(sys.argv[1], 'rb').read()[0x81184:0x81184 + 0x1800]
l, m = map(int, sys.argv[2].split(','))
pts = [tuple(map(int, p.split(','))) for p in sys.argv[3:]]
res = []
for p in pts:
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, u); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(l, m); time.sleep(3)
    g = GDB(timeout=30); g.cmd('?'); ram = g.read(0x80000000, 0x200000)
    open('probe.bin', 'wb').write(ram)
    out = subprocess.run([sys.executable, 'objs.py', 'probe.bin'], capture_output=True, text=True).stdout
    H = int([ln for ln in out.splitlines() if 'HarryPotter' in ln][0].split()[1], 16) | 0x80000000
    g.write(H + 0x34, struct.pack('<iii', *p)); g.cont(); g.s.close(); time.sleep(3)
    g = GDB(timeout=30); g.cmd('?'); ram = g.read(0x80000000, 0x200000); g.cont(); g.s.close()
    print(p, '->', struct.unpack_from('<iii', ram, (H & 0x1fffff) + 0x34), hex(H))
    res.append((p, H, ram))
pickle.dump(res, open('roomprobe_%d_%d.pkl' % (l, m), 'wb'))
