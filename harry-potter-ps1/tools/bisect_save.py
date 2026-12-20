# Test copy only: start from the user's save block with the test save's story flags, then take ranges of the
# test save's bytes and see which one moves the collectible at x, z in area L M.
import sys, time
from gdb import GDB
from alloclog import run
L, M, X, Z = map(int, sys.argv[1:5])
u = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
t = open('st/test_saveblock.bin', 'rb').read()
u[0x14F5:0x14F5 + 32] = t[0x14F5:0x14F5 + 32]
def number_with(lo, hi):
    blk = bytearray(u); blk[lo:hi] = t[lo:hi]
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(L, M)
    hit = [f for f, s, x, z in log if x == X and z == Z]
    return hit[0] if hit else None
ref = number_with(0, 0)
print('user save with test story flags ->', ref, flush=True)
found = []
def search(lo, hi):
    if u[lo:hi] == t[lo:hi]: return
    v = number_with(lo, hi)
    print('test bytes +%04x-%04x -> %s' % (lo, hi - 1, v), flush=True)
    if v == ref: return
    if hi - lo == 1: found.append((hex(lo), u[lo], t[lo], v - ref)); return
    mid = (lo + hi) // 2
    search(lo, mid); search(mid, hi)
search(0, 0x1800)
print('save bytes that move it (offset, user, test, change):', found)
