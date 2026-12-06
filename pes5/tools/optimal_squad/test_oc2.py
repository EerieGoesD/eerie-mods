import sys, struct
import oc_build as o
from asm import assemble
from emu import Emu
d = open(sys.argv[1], 'rb').read()
SCREEN = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x8a6280
cave, L = assemble(o.BASE, o.fill(o.source2()))
T = SCREEN + 664
def nm(e, pid):
    p = e.call(0x224480, (pid,), sp=0x7f0000) & 0x1ffffff
    return bytes(e.m[p - 52:p - 20]).decode('utf-16-le', 'replace').split('\0')[0]
for mode in (0, 1, 2):
    e = Emu(d)
    for a, w in cave.items(): e.wr(a, 4, w)
    for a, w in o.data(): e.wr(a, 4, w)
    for f in (0x895af0, 0x874260, 0x324ee0):
        e.wr(f, 4, 0x03e00008); e.wr(f + 4, 4, 0)
    e.call(L['ocmain'], (SCREEN, mode), sp=0x7f0000, max_steps=600_000_000)
    order = list(e.m[T + 2034:T + 2045])
    ids = [struct.unpack_from('<H', d, T + 900 + 2 * r)[0] for r in order]
    print('mode', mode, 'cells', list(e.m[T + 2163:T + 2174]), 'steps', e.steps)
    print('  ', [(nm(e, pid), d[T + 352 + r]) for pid, r in zip(ids, order)])
