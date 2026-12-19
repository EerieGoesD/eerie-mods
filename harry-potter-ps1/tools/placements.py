# Find each WAD's object placement table (0x40-byte records the map spawner at 0x36b54 walks) and list them.
# Record: +0 rot shorts, +8 x, +0xc y, +0x10 z, +0x14 0, +0x18 code offset in DPSX, +0x3c flags (0x400 = not spawned).
import os, re, struct, sys, json
def chunks(d):
    out = {}
    p = 4
    while p + 8 <= len(d):
        tag = d[p:p+4]; sz = struct.unpack_from('<I', d, p+4)[0]
        if not all(32 <= c < 127 for c in tag):
            break
        out[tag.decode()] = (p + 8, sz)
        p = p + 8 + sz
        # chunks are padded so the next tag is 4-aligned in some files and 2-aligned in others
        if p % 4 and not all(32 <= c < 127 for c in d[p:p+4]):
            p = (p + 3) & ~3
    return out
def find_table(d, lo, hi):
    size = hi - lo
    best = (0, 0)
    a = lo
    while a + 0x40 <= hi:
        n = 0
        b = a
        while b + 0x40 <= hi:
            code, = struct.unpack_from('<I', d, b + 0x18)
            z0, = struct.unpack_from('<I', d, b + 0x14)
            if not (z0 == 0 and 0 < code < size and code % 4 == 0):
                break
            n += 1; b += 0x40
        if n > best[1]:
            best = (a, n)
        a += 4 if n == 0 else 0x40 * n
    return best
names_re = re.compile(rb'([A-Z][A-Za-z0-9_]{2,})\x00(\xcd*)')
def strat_names(d, lo, hi):
    # a strat name is a string that ends right before a 4-aligned start (cd padding)
    out = []
    for m in names_re.finditer(d, lo, hi):
        end = m.end()
        if end % 4 == 0 or (end - lo) % 4 == 0:
            out.append((end, m.group(1).decode()))
    return out
if __name__ == '__main__':
    d0 = sys.argv[1]
    res = {}
    for fn in sorted(os.listdir(d0)):
        if not re.match(r'T1L\dM\d{3}\.WAD', fn):
            continue
        d = open(os.path.join(d0, fn), 'rb').read()
        ch = chunks(d)
        if 'XSPD' not in ch:
            print(fn, 'chunks', list(ch)); continue
        lo, sz = ch['XSPD']
        hi = lo + sz
        a, n = find_table(d, lo, hi)
        # header: a u16 count == n somewhere before
        print(fn, 'dpsx %x+%x table %x n %d' % (lo, sz, a, n))
