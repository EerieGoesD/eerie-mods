# Test copy only: find the story flags (0-255) that move a collectible's number in one area. Starts from the
# user's save block with the given base flags, sets a set of flags, loads the area (alloclog) and reads the
# number of the collectible at the given position. Usage: bisect_flag.py L M x z base(0|1|test) [lo hi]
import sys, json, time
from gdb import GDB
from alloclog import run
L, M, X, Z = map(int, sys.argv[1:5]); basemode = sys.argv[5]
u = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
t = open('st/test_saveblock.bin', 'rb').read()
base = bytearray(t[0x14F5:0x14F5 + 32]) if basemode == 'test' else bytearray((b'\xff' if basemode == '1' else b'\0') * 32)
if basemode == '0+1': base = bytearray(32); base[0] = 2          # all clear but story flag 1
def number_with(flags_on):
    blk = bytearray(u); fl = bytearray(base)
    for n in flags_on: fl[n >> 3] ^= 1 << (n & 7)     # toggle from the base
    blk[0x14F5:0x14F5 + 32] = fl
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(L, M)
    hit = [f for f, s, x, z in log if x == X and z == Z]
    return hit[0] if hit else None
ref = number_with([])
lo, hi = (int(sys.argv[6]), int(sys.argv[7])) if len(sys.argv) > 7 else (0, 256)
found = []
def search(lo, hi):
    v = number_with(range(lo, hi))
    print('toggle %d-%d -> %s (base %s)' % (lo, hi - 1, v, ref), flush=True)
    if v == ref: return
    if hi - lo == 1: found.append((lo, v - ref)); return
    mid = (lo + hi) // 2
    search(lo, mid); search(mid, hi)
search(lo, hi)
print('flags that move it:', found)
