# Test copy only: hold Up (set the buttons the game reads each logic tick) and, at every drawn frame, read Harry's
# object. Shows which of Harry's values change on drawn frames that had no logic tick before them.
import struct
from gdb import GDB
HARRY = 0x801AEC48
INPUT, SWAP, LOGIC = 0x80013a74, 0x800140f0, 0x80027684
g = GDB(timeout=60); g.cmd('?')
for b in (INPUT, SWAP, LOGIC): g.bp(b)
frames = []; ticked = False
while len(frames) < 24:
    g.cont(); g.wait_stop(20)
    pc = g.regs()[37] | 0x80000000
    if pc == INPUT:
        g.setreg(4, 0x10); continue
    if pc == LOGIC:
        ticked = True; continue
    frames.append((ticked, g.read(HARRY, 0x180))); ticked = False
for b in (INPUT, SWAP, LOGIC): g.bp(b, False)
g.cont(); g.s.close()
moving = set()
for i in range(1, len(frames)):
    a, b = frames[i - 1][1], frames[i][1]
    for o in range(0, 0x180, 4):
        if a[o:o + 4] != b[o:o + 4]: moving.add(o)
print('offsets that change while walking:', [hex(o) for o in sorted(moving)][:40])
for o in sorted(moving)[:12]:
    row = []
    for t, d in frames:
        row.append(('T' if t else '.') + str(struct.unpack_from('<i', d, o)[0]))
    print(hex(o), ' '.join(row[:14]))
