import struct, sys, json
from emu import Emu
from variants import role, RN
d = open(sys.argv[1] if len(sys.argv) > 1 else 'ram_lu.bin', 'rb').read()
TEAM = 0x8a6518
CAT = [0, 2, 1, 1, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11]
CN = ['GK','SW','CB','SB','DMF','WB','CMF','SMF','AMF','WF','SS','CF']
e = Emu(d)
cnt = min(d[TEAM+4], 32)
pl = []
for r in range(cnt):
    pid = struct.unpack_from('<H', d, TEAM+900+2*r)[0]
    if not pid or not d[TEAM+224+r] or not d[TEAM+192+r]: continue
    p = e.call(0x224480, (pid,), sp=0x7f0000) & 0xffffffff
    ov = e.call(0x2573f0, (p, 30), sp=0x7f0000)
    b = lambda o: e.rd(p+o, 1)
    m = ((b(3)>>6)&3) | (((b(7)>>4)&15)<<2) | (((b(11)>>4)&15)<<6) | (((b(15)>>4)&3)<<10)
    pl.append((r, pid, ov, m))
names = {}
for r, pid, ov, m in pl:
    a = 0x4f1aec + 124*r
    names[r] = d[a:a+32].decode('utf-16-le').split('\0')[0]
    print(r, names[r], ov, [CN[k] for k in range(12) if m>>k&1])
V = json.load(open('variants.json'))
def solve(cells):
    cats = [CAT[role(c)] for c in cells]
    n = [cats.count(k) for k in range(12)]
    w = []; S = 1
    for k in range(12): w.append(S); S *= n[k]+1
    dp = [-1]*S; dp[0] = 0
    ch = []
    for r, pid, ov, m in pl:
        c = [255]*S
        for s in range(S-1, -1, -1):
            if dp[s] < 0: continue
            for k in range(12):
                if m>>k&1 and (s//w[k])%(n[k]+1) < n[k]:
                    t = s+w[k]
                    if dp[s]+ov > dp[t]: dp[t] = dp[s]+ov; c[t] = k
        ch.append(c)
    return dp[S-1], S, (n, w, ch)
res = []
for f, vi, fam, lev, num, cells in V:
    tot, S, aux = solve(cells)
    res.append((tot, f, vi, fam, lev, num, S))
res.sort(key=lambda x: -x[0])
for x in res[:25]: print(x)
print('max S', max(x[6] for x in res), 'feasible', sum(1 for x in res if x[0] >= 0))
