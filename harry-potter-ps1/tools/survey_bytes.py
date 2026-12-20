# Test copy only: user's save block (story flag 1 clear) and the test save's story flags (flag 1 set): log every
# byte var handed out in the areas with bean packets and horklump nests, to survey_bytes.json.
import json, time, os
os.environ['BPS'] = '80037e60,80037f14'
from gdb import GDB
from alloclog import run
u = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
t = open('st/test_saveblock.bin', 'rb').read()
maps = [(2, 2), (2, 3), (2, 6), (3, 1), (3, 2)]
out = {}
import struct
blocks = {}; a = 0x6ac7c; fb = 0x100; ram = open('st/deck_hedwig.bin', 'rb').read()
while struct.unpack_from('<I', ram, a)[0]:
    lv, mp, nb, nf = struct.unpack_from('<4I', ram, a); blocks[(lv, mp)] = (fb, nf); fb += nf; a += 16
for label, fl in (('user', u[0x14F5:0x14F5 + 32]), ('teststory', t[0x14F5:0x14F5 + 32]), ('ownon', u[0x14F5:0x14F5 + 32])):
    for l, m in maps:
        blk = bytearray(u); blk[0x14F5:0x14F5 + 32] = fl
        if label == 'ownon':
            lo, n = blocks[(l, m)]
            for f in range(lo, lo + n): blk[0x14F5 + (f >> 3)] |= 1 << (f & 7)
        g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
        name, log = run(l, m)
        out['%s_L%dM%d' % (label, l, m)] = log
        print(label, name.decode(), len(log), flush=True)
        json.dump(out, open('survey_bytes.json', 'w'))
