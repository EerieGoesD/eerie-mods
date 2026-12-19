# Bytes of primitives drawn after the pause menu returns (0x80030460) until the buffer swap (0x800140f0).
from gdb import GDB
g = GDB(timeout=30); g.cmd('?')
def used():
    idx = g.r32(0x80077870)
    return g.r32(0x80078E64 + idx * 4) - g.r32(0x80078E74 + idx * 4), idx
out = []
for _ in range(4):
    g.bp(0x80030460); g.cont(); g.wait_stop(10); a, i1 = used(); g.bp(0x80030460, False)
    g.bp(0x800140f0); g.cont(); g.wait_stop(10); b, i2 = used(); g.bp(0x800140f0, False)
    out.append((a, b, b - a, i1, i2))
g.cont(); g.s.close()
for a, b, d, i1, i2 in out: print('after menu 0x%x, frame end 0x%x, drawn after 0x%x (idx %d %d)' % (a, b, d, i1, i2))
