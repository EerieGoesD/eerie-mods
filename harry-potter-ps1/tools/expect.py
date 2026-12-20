# What the Collection screen should list, worked out in Python from the live save data (test copy only).
import sys
sys.path.insert(0, 'collection')
from areas import table, moved
from gdb import GDB
g = GDB(timeout=30); g.cmd('?')
B = 0x80081184
flags = g.read(B + 0x14F5, 0x200); bvars = g.read(B + 0x12D9, 0x200)
g.cont(); g.s.close()
flag = lambda n: flags[n >> 3] >> (n & 7) & 1
def now(n, rules):
    # the number this collectible has in this save (areas.shift_rules)
    return moved(n, rules, flag)
bv = lambda n: max(0, (bvars[n] ^ 0x80) - 0x80)
rows = []
for name, items, rules in table():
    beans = [0, 0, 0, 0]; cards = []
    for i, n, k in items:
        if k < 4: beans[k] += sum(1 - flag(now(f, rules)) for f in range(i, i + n))
        elif k == 5: cards += [c for c in range(i, i + n) if not flag(170 + c)]
        elif k < 12: beans[k - 8] += sum(max(0, 5 - bv(v)) for v in range(i, i + n))
        else: beans[k - 12] += max(0, n - bv(i))
    if any(beans) or cards:
        rows.append((name, beans, cards))
ROWS = 7
tot = [sum(sum(b) for _, b, _ in rows), sum(len(c) for _, _, c in rows)]
for r, (name, beans, cards) in enumerate(rows):
    if r % ROWS == 0: print('--- page', r // ROWS + 1)
    print('%-22s %-5s %s' % (name, sum(beans) or '', len(cards) or ''))
    if r % ROWS == ROWS - 1 or r == len(rows) - 1: print('%-22s %-5s %s' % ('Total Left', *tot))
