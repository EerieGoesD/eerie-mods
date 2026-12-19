# Walk the game's live object lists in a RAM dump and name each object by the strat whose code its PC is in.
import struct, re, sys
r = open(sys.argv[1] if len(sys.argv) > 1 else 'ram1.bin', 'rb').read()[:0x200000]
def w(a): return struct.unpack_from('<I', r, a & 0x1fffff)[0]
def h(a): return struct.unpack_from('<h', r, a & 0x1fffff)[0]
def hu(a): return struct.unpack_from('<H', r, a & 0x1fffff)[0]
names = [(m.start(), m.group(1).decode()) for m in re.finditer(rb'([A-Z][A-Za-z0-9_]{2,})\x00(?:\xcd){0,3}', r)]
import bisect
pos = [p for p, n in names]
def strat_of(pc):
    i = bisect.bisect_right(pos, pc) - 1
    return names[i][1] if i >= 0 else '?'
def walk(head):
    out = []
    o = w(head)
    seen = set()
    while o and o not in seen and len(out) < 2000:
        seen.add(o)
        out.append(o & 0x1fffff)
        o = w((o & 0x1fffff) + 0xc)
    return out
if __name__ == '__main__':
    for head in (0x78a18, 0x78a20):
        objs = walk(head)
        print('list', hex(head), len(objs))
        for o in objs:
            pc = w(o)
            print('  obj %06x pc %06x %-28s myflag %4d mybyte %4d flags9c %08x' % (o, pc, strat_of(pc & 0x1fffff), hu(o + 0xc2), hu(o + 0x152), w(o + 0x9c)))
