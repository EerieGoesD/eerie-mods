import struct, sys
from emu import Emu
d = open(sys.argv[1], 'rb').read()
S = 0x8a6280; T = S + 664
e = Emu(d)
def role(c):
    if c == 0: return 0
    if c == 5: return 3
    if c == 4: return 2
    if c < 8: return 1
    if c == 8: return 4
    if c == 9: return 5
    if c < 15: return 6
    if c == 15: return 7
    if c == 16: return 8
    if c < 22: return 9
    if c == 22: return 10
    if c == 23: return 11
    if c < 29: return 12
    if c == 29: return 13
    if c == 30: return 14
    if c < 36: return 15
    if c < 41: return 16
    return 0
CAT = [0, 2, 1, 1, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11]
ovr = lambda p: (sum(e.call(0x2573f0, (p, i), sp=0x7f0000) for i in range(26)) + 13) // 26
side = d[S]; rb = 0x55dda5 + side * 26752
pl = []
for r in range(min(d[T + 4], 32)):
    pid = struct.unpack_from('<H', d, T + 900 + 2 * r)[0]
    p = e.call(0x224480, (pid,), sp=0x7f0000) & 0xffffffff
    b = lambda o: e.rd(p + o, 1)
    msk = ((b(3) >> 6) & 3) | (((b(7) >> 4) & 15) << 2) | (((b(11) >> 4) & 15) << 6) | (((b(15) >> 4) & 3) << 10)
    rec = next((rb + 836 * j for j in range(32) if d[rb + 836 * j + 119: rb + 836 * j + 143] == d[p & 0x1ffffff:(p & 0x1ffffff) + 24]), None)
    w2 = ovr(rec + 79) if rec else ovr(p)
    pl.append((r, ovr(p), w2, d[T + 352 + r], msk))
print([(r, o, w2, c) for r, o, w2, c, _ in pl])
# variants: cells from the game's own generator on a copy of block 0
vars_ = []
for f in range(8):
    q = struct.unpack_from('<I', d, 0x8a0e00 + 4 * f)[0] & 0x1ffffff
    while d[q] < 21:
        fam, lev = d[q], d[q + 1]
        g = Emu(d); g.m[0x700000:0x700000 + 171] = d[T + 2142:T + 2142 + 171]
        g.call(0x880230, (0, 0x700000, fam, lev, 0), sp=0x7f0000)
        vars_.append((fam, lev, list(g.m[0x700000 + 21:0x700000 + 32]))); q += 3
def solve(cells, W):
    cats = [CAT[role(c)] for c in cells]; n = [cats.count(k) for k in range(12)]
    w = []; Sz = 1
    for k in range(12): w.append(Sz); Sz *= n[k] + 1
    dp = [-1] * Sz; dp[0] = 0; ch = []
    for i, (r, o, w2, c, m) in enumerate(pl):
        cc = [255] * Sz
        for s in range(Sz - 1, -1, -1):
            if dp[s] < 0: continue
            for k in range(12):
                if m >> k & 1 and (s // w[k]) % (n[k] + 1) < n[k] and dp[s] + W[i] > dp[s + w[k]]:
                    dp[s + w[k]] = dp[s] + W[i]; cc[s + w[k]] = k
        ch.append(cc)
    t = Sz - 1; pick = {}
    if dp[t] >= 0:
        for i in range(len(pl) - 1, -1, -1):
            k = ch[i][t]
            if k != 255: pick[pl[i][0]] = k; t -= w[k]
    return dp[Sz - 1], pick
for mode in (0, 1, 2):
    W = [o if mode == 0 else (o + (4 - c) * 1000 if c <= 4 else o) if mode == 1 else w2 for r, o, w2, c, m in pl]
    best = max(((solve(cells, W), fam, lev, cells) for fam, lev, cells in vars_), key=lambda x: x[0][0])
    (tot, pick), fam, lev, cells = best
    print('mode', mode, 'total', tot, 'fam', fam, 'lev', lev, 'cells', cells, 'XI roster', sorted(pick))
