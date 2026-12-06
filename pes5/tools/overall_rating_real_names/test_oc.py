import struct, sys, time
import build
from emu import Emu
from variants import role, RN
d = open(sys.argv[1] if len(sys.argv) > 1 else 'ram_lu.bin', 'rb').read()
SCREEN = 0x8a6280
TEAM = SCREEN + 664
e = Emu(d)
for a, w in build.cave.items(): e.wr(a, 4, w)
for a, w in build.oc_data: e.wr(a, 4, w)
stub = '--stub' in sys.argv
if stub:
    for f in (0x895af0, 0x874260, 0x324ee0):
        e.wr(f, 4, 0x03e00008); e.wr(f + 4, 4, 0)
old_order = list(e.m[TEAM+2034:TEAM+2066])
old_refs = [e.m[TEAM+o] for o in (2136,2137,2138,2139,2140,2141,2006,2007)]
t = time.time()
e.call(build.L['ocmain'], (SCREEN,), sp=0x7f0000, max_steps=400_000_000)
print('steps', e.steps, 'secs', round(time.time() - t, 1))
cells = list(e.m[TEAM+2142+21:TEAM+2142+32])
order = list(e.m[TEAM+2034:TEAM+2066])
nm = lambda r: d[0x4f1aec+124*r:0x4f1aec+124*r+32].decode('utf-16-le').split('\0')[0]
print('cells', cells, [RN[role(c)] for c in cells])
print('old order', old_order)
print('new order', order)
for p in range(11): print(p, RN[role(cells[p])], nm(order[p]))
print('refs old', old_refs, 'new', [e.m[TEAM+o] for o in (2136,2137,2138,2139,2140,2141,2006,2007)])
OCB = build.OCB
print('best total check: P', None, 'S', struct.unpack_from('<I', e.m, OCB+848)[0])
