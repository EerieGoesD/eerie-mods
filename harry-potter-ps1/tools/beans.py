# Per WAD: each placed bean strat, its colour (var 0xa7 set in its entry code: 1 yellow, 2 blue, 3 green, 4 red) and use of its own flag.
import os, re, struct, sys
from census import census
from placements import chunks
COL = {1: 'yellow', 2: 'blue', 3: 'green', 4: 'red'}
def words(d, a, n):
    return [struct.unpack_from('<I', d, a + 4 * i)[0] for i in range(n)]
def entry_info(d, lo, code, n=40):
    ws = words(d, lo + code, n)
    col = None; myflag = False
    for i, v in enumerate(ws):
        if v == 0x00a70040 and i > 0 and (ws[i - 1] & 0xffff) == 0x44:
            col = (ws[i - 1] >> 16) // 0x1000
        if v & 0xffff in (0x1b9, 0x1ba):
            myflag = True
    return col, myflag
if __name__ == '__main__':
    d0 = sys.argv[1]
    pat = re.compile(sys.argv[2] if len(sys.argv) > 2 else 'Hub\\dItem|HubItemPacket|Bean|Frog|Card|CARD|Cracker')
    tot = {}
    for fn in sorted(os.listdir(d0)):
        if not re.match(r'T1L\dM\d{3}\.WAD', fn):
            continue
        p = os.path.join(d0, fn)
        d = open(p, 'rb').read()
        lo, sz = chunks(d)['XSPD']
        t, n, recs = census(p)
        out = {}
        for r in recs:
            if not pat.search(r['name']):
                continue
            col, mf = entry_info(d, lo, r['code'])
            k = '%s/%s%s%s' % (r['name'], COL.get(col, col), '/flag' if mf else '', '/SKIP' if r['skip'] else '')
            out[k] = out.get(k, 0) + 1
            if col in COL and 'Hub' in r['name']:
                tot[COL[col]] = tot.get(COL[col], 0) + 1
        if out:
            print(fn[:8], out)
    print('placed beans by colour', tot)
