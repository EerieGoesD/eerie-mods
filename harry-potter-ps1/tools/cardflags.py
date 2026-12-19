# Every place a script pushes a constant 170..187 (card flags?), with the nearest strat name before it.
import os, re, struct, sys
from placements import chunks
NAME = re.compile(rb'([A-Za-z][A-Za-z0-9_]{2,})\x00\xcd*')
d0 = sys.argv[1]
for fn in sorted(os.listdir(d0)):
    if not re.match(r'T1L\dM\d{3}\.WAD', fn):
        continue
    d = open(os.path.join(d0, fn), 'rb').read()
    lo, sz = chunks(d)['XSPD']
    names = [(m.start(), m.group(1).decode()) for m in NAME.finditer(d, lo, lo + sz)]
    import bisect
    pos = [p for p, _ in names]
    hits = []
    for a in range(lo, lo + sz - 8, 4):
        if struct.unpack_from('<I', d, a)[0] == 0x45:
            v = struct.unpack_from('<i', d, a + 4)[0]
            if v % 4096 == 0 and 168 <= v // 4096 <= 190:
                nx = [struct.unpack_from('<I', d, a + 8 + 4 * i)[0] & 0xffff for i in range(3)]
                j = bisect.bisect_right(pos, a) - 1
                hits.append('%s:%d>%s' % (names[j][1] if j >= 0 else '?', v // 4096, ','.join('%x' % x for x in nx)))
    if hits:
        print(fn[:8], ' | '.join(hits))
