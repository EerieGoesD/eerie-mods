# Find every script that adds 1 to the card count (byte var 35) and the flag it sets near it.
import os, re, struct, sys
from placements import chunks
NAME = re.compile(rb'([A-Za-z][A-Za-z0-9_ ]{2,})\x00')
d0 = sys.argv[1]
for fn in sorted(os.listdir(d0)):
    if not re.match(r'T1L\dM\d{3}\.WAD', fn):
        continue
    d = open(os.path.join(d0, fn), 'rb').read()
    lo, sz = chunks(d)['XSPD']
    al = lo % 4
    for a in range(lo, lo + sz - 8, 2):
        if struct.unpack_from('<I', d, a)[0] == 0x45 and struct.unpack_from('<I', d, a + 4)[0] == 0x23000:
            ws = [struct.unpack_from('<I', d, a + 4 * i)[0] for i in range(-12, 16)]
            if not any(w & 0xffff == 0x175 for w in ws[12:20]):
                continue
            # name before
            seg = d[max(lo, a - 0x3000):a]
            names = NAME.findall(seg)
            nm = names[-1].decode() if names else '?'
            # flags set nearby: pushw K; pushs 4096; setflag
            fl = []
            for i in range(len(ws) - 3):
                if ws[i] == 0x45 and ws[i + 2] & 0xffff == 0x44 and ws[i + 3] & 0xffff == 0x176:
                    fl.append(ws[i + 1] / 4096)
                if ws[i] & 0xffff == 0x176:
                    pass
            print(fn[:8], hex(a - lo), nm, 'flags', fl, ' '.join('%x' % w for w in ws))
