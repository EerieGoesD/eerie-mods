# What the Collection screen should list, worked out in Python from the live save data (test copy only).
import sys
sys.path.insert(0, 'collection')
from areas import table
from gdb import GDB
g = GDB(timeout=30); g.cmd('?')
B = 0x80081184
flags = g.read(B + 0x14F5, 0x200); bvars = g.read(B + 0x12D9, 0x200)
g.cont(); g.s.close()
flag = lambda n: flags[n >> 3] >> (n & 7) & 1
bv = lambda n: max(0, (bvars[n] ^ 0x80) - 0x80)
rows = []
for name, items in table():
    beans = [0, 0, 0, 0]; frogs = 0; cards = []
    for i, n, k in items:
        if k < 4: beans[k] += sum(1 - flag(f) for f in range(i, i + n))
        elif k == 4: frogs += sum(1 - flag(f) for f in range(i, i + n))
        elif k == 5: cards += [c for c in range(i, i + n) if not flag(170 + c)]
        elif k < 12: beans[k - 8] += sum(max(0, 5 - bv(v)) for v in range(i, i + n))
        else: beans[k - 12] += max(0, n - bv(i))
    if any(beans) or frogs or cards:
        rows.append((name, beans, frogs, cards))
for r, (name, beans, frogs, cards) in enumerate(rows):
    if r % 8 == 0: print('--- page', r // 8 + 1)
    print('%-22s %-16s %-3s %s' % (name, ' '.join('%s%d' % ('ybgr'[c], beans[c]) for c in range(4) if beans[c]), frogs or '', ' '.join(map(str, cards))))
