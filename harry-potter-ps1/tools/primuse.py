# Measure how much of the frame's primitive buffer was used, at the buffer swap (0x800140f0), over N frames.
import sys
from gdb import GDB
N = int(sys.argv[1]) if len(sys.argv) > 1 else 6
g = GDB(timeout=30); g.cmd('?')
g.bp(0x800140f0)
use = []
for _ in range(N):
    g.cont(); g.wait_stop(10)
    idx = g.r32(0x80077870)
    cur = g.r32(0x80078E64 + idx * 4)
    s0, s1 = g.r32(0x80078E74), g.r32(0x80078E78)
    st = g.r32(0x80078E74 + idx * 4)
    use.append(cur - st)
size = s1 - s0
g.bp(0x800140f0, False)
g.cont(); g.s.close()
print('buffer size 0x%x, used per frame max 0x%x min 0x%x, room left 0x%x' % (size, max(use), min(use), size - max(use)))
