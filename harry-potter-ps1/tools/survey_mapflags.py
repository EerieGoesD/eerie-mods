# Test copy only: user's save block; for each area set its own flags (its block in the table at 0x8006AC7C) all
# on, then all off, log the numbers (alloclog) and save to survey_mapflags.json.
import json, time, struct
from gdb import GDB
from alloclog import run
u = open('st/deck_hedwig.bin', 'rb').read()
blk0 = bytearray(u[0x81184:0x81184 + 0x1800])
# flag blocks per (level, map), as the game works them out (0x80016D58)
blocks = {}; a = 0x6ac7c; fb = 0x100
while struct.unpack_from('<I', u, a)[0]:
    lv, mp, nb, nf = struct.unpack_from('<4I', u, a); blocks[(lv, mp)] = (fb, nf); fb += nf; a += 16
maps = [(1,1),(3,8),(1,2),(1,3),(1,4),(8,3),(1,5),(1,8),(1,9),(2,1),(3,3),(2,2),(8,2),(2,3),(2,5),(2,6),(3,1),(3,2),(8,1),(4,1),(8,4),(4,2),(4,4),(7,1),(6,5),(4,8),(4,9),(4,3)]
out = {}
for l, m in maps:
    lo, n = blocks[(l, m)]
    for mode in (1, 0):
        blk = bytearray(blk0)
        for f in range(lo, lo + n):
            if mode: blk[0x14F5 + (f >> 3)] |= 1 << (f & 7)
            else: blk[0x14F5 + (f >> 3)] &= ~(1 << (f & 7)) & 0xff
        g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
        name, log = run(l, m)
        out['L%dM%d_%d' % (l, m, mode)] = log
        print(name.decode(), mode, len(log), flush=True)
        json.dump(out, open('survey_mapflags.json', 'w'))
