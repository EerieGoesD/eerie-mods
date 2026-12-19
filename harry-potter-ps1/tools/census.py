# For every level WAD: find the placement table (the u16 count in the level header), name each record's strat.
import os, re, struct, sys, bisect, json
from placements import chunks
NAME = re.compile(rb'([A-Za-z][A-Za-z0-9_]{2,})\x00\xcd*')
def table(d, lo, hi):
    # longest run of 0x40 records with +0x14 == 0, code%4==0, code<size, byte +0x3e == 0x7f
    size = hi - lo
    best = (0, 0)
    for a in range(lo, hi - 0x40, 2):
        n = 0; b = a
        while b + 0x40 <= hi:
            r = struct.unpack_from('<16I', d, b)
            sx = lambda v: v - (1 << 32) if v & 0x80000000 else v
            if not (r[5] == 0 and r[6] % 4 == 0 and 0 < r[6] < size and (r[15] & 0xff00ffff) & ~0x7ff == 0
                    and abs(sx(r[2])) < 0x80000 and abs(sx(r[3])) < 0x80000 and abs(sx(r[4])) < 0x80000
                    and (r[13] == 0xffffffff or r[13] < size) and (r[8] == 0xffffffff or r[8] < size) and r[7] < 0x100):
                break
            n += 1; b += 0x40
        if n > best[1]:
            best = (a, n)
    return best
def names(d, lo, hi):
    out = []
    for m in NAME.finditer(d, lo, hi):
        out.append((m.start() - lo, m.group(1).decode()))
    return out
def census(path):
    d = open(path, 'rb').read()
    ch = chunks(d)
    lo, sz = ch['XSPD']
    hi = lo + sz
    t, n = table(d, lo, hi)
    nm = names(d, lo, hi)
    pos = [p for p, _ in nm]
    recs = []
    for i in range(n):
        a = t + i * 0x40
        r = struct.unpack_from('<16I', d, a)
        code = r[6]
        j = bisect.bisect_right(pos, code) - 1
        recs.append(dict(i=i, code=code, name=nm[j][1] if j >= 0 else '?', x=r[2], y=r[3], z=r[4], skip=(r[15] & 0x400) > 0, a3=r[9] & 0xffff))
    return t, n, recs
if __name__ == '__main__':
    d0 = sys.argv[1]
    want = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
    allc = {}
    for fn in sorted(os.listdir(d0)):
        m = re.match(r'T1L(\d)M(\d{3})\.WAD', fn)
        if not m:
            continue
        t, n, recs = census(os.path.join(d0, fn))
        cnt = {}
        for r in recs:
            cnt[r['name']] = cnt.get(r['name'], 0) + 1
        sel = {k: v for k, v in cnt.items() if (want.search(k) if want else True)}
        print(fn, 'table %x n %d' % (t, n), sel)
