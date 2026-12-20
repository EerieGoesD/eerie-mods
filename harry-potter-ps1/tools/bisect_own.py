# Test copy only: user's save block with story flags from 'user' or 'test'; area's own flags all clear; set the
# flags in [lo, hi) and read the number of the collectible at x, z in area L M. Finds the flags that move it.
import sys, time
from gdb import GDB
from alloclog import run
L, M, X, Z = map(int, sys.argv[1:5]); story = sys.argv[5]; LO, HI = int(sys.argv[6]), int(sys.argv[7])
u = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
t = open('st/test_saveblock.bin', 'rb').read()
if story == 'test': u[0x14F5:0x14F5 + 32] = t[0x14F5:0x14F5 + 32]
for f in range(LO, HI): u[0x14F5 + (f >> 3)] &= ~(1 << (f & 7)) & 0xff
def number_with(lo, hi):
    blk = bytearray(u)
    for f in range(lo, hi): blk[0x14F5 + (f >> 3)] |= 1 << (f & 7)
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(L, M)
    hit = [f for f, s, x, z in log if x == X and z == Z]
    return hit[0] if hit else None
ref = number_with(0, 0)
print('own flags clear ->', ref, flush=True)
found = []
def search(lo, hi):
    v = number_with(lo, hi)
    print('set %d-%d -> %s' % (lo, hi - 1, v), flush=True)
    if v == ref: return
    if hi - lo == 1: found.append((lo, v - ref)); return
    mid = (lo + hi) // 2
    search(lo, mid); search(mid, hi)
search(LO, HI)
print('own flags that move it:', found)
