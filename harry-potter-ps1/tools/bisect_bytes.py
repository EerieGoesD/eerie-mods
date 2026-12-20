# Test copy only: user's save block, story flags as given (all set), and the save's byte counters in [lo, hi)
# taken from the test save instead; reads the number of the collectible at x, z in area L M.
import sys, time
from gdb import GDB
from alloclog import run
L, M, X, Z = map(int, sys.argv[1:5])
u = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
t = open('st/test_saveblock.bin', 'rb').read()
u[0x14F5:0x14F5 + 32] = b'\xff' * 32
B = 0x12D9; NB = 0x14F5 - 0x12D9
def number_with(lo, hi):
    blk = bytearray(u); blk[B + lo:B + hi] = t[B + lo:B + hi]
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(L, M)
    hit = [f for f, s, x, z in log if x == X and z == Z]
    return hit[0] if hit else None
ref = number_with(0, 0)
found = []
def search(lo, hi):
    if all(u[B + i] == t[B + i] for i in range(lo, hi)): return
    v = number_with(lo, hi)
    print('test bytes %d-%d -> %s (base %s)' % (lo, hi - 1, v, ref), flush=True)
    if v == ref: return
    if hi - lo == 1: found.append((lo, u[B + lo], t[B + lo], v - ref)); return
    mid = (lo + hi) // 2
    search(lo, mid); search(mid, hi)
search(0, NB)
print('byte counters that move it (index, user value, test value, change):', found)
