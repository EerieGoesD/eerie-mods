# From each area copy: placement records (RAM, header at *0x80078AC4: +4 count, +0x28 params base, +0x30 table)
# and their parameters; print every record whose parameters name another level file (level, map pair).
import struct, glob, os, re
from census import census
def recs_of(path):
    r = open(path, 'rb').read()[:0x200000]
    w = lambda a: struct.unpack_from('<I', r, a & 0x1fffff)[0]
    hdr = w(0x78ac4) & 0x1fffff
    n = struct.unpack_from('<H', r, hdr + 4)[0]; tab = w(hdr + 0x30) & 0x1fffff
    out = []
    for i in range(n):
        rec = struct.unpack_from('<16I', r, tab + i * 0x40)
        cnt, p = rec[7], rec[8] & 0x1fffff
        ps = [struct.unpack_from('<i', r, p + 4 * k)[0] / 4096 for k in range(cnt)] if p and cnt < 64 else []
        out.append((i, rec, ps))
    return out
if __name__ == '__main__':
    for f in sorted(glob.glob('st/L*.bin')):
        m = re.search(r'L(\d)M(\d)', f); l, mp = int(m.group(1)), int(m.group(2))
        names = [x['name'] for x in census('wad/T1L%dM%03d.WAD' % (l, mp))[2]]
        for i, rec, ps in recs_of(f):
            if re.search(r'Door|Portrait|Exit|Level|Warp|Trigger', names[i]) and ps:
                print('L%dM%d' % (l, mp), i, names[i], [round(x, 2) for x in ps[:8]])
