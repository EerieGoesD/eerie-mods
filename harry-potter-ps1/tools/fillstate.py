# Test copy only: mark every collectible picked up except the areas named, or restore the saved flags.
import sys, pickle, time
sys.path.insert(0, 'collection')
from areas import table, moved
from gdb import GDB
B = 0x80081184; FL, BV = B + 0x14F5, B + 0x12D9
g = GDB(timeout=30); g.cmd('?')
if sys.argv[1] == 'restore':
    fl, bv = pickle.load(open('st/fill_orig.pkl', 'rb'))
    g.write(FL, fl); g.write(BV, bv)
    print('restored', g.read(FL, 0x200) == fl and g.read(BV, 0x200) == bv)
    import os; os.remove('st/fill_orig.pkl')
else:
    keep = set(sys.argv[2:])
    fl = bytearray(g.read(FL, 0x200)); bv = bytearray(g.read(BV, 0x200))
    import os
    os.makedirs('st', exist_ok=True)
    if not os.path.exists('st/fill_orig.pkl'): pickle.dump((bytes(fl), bytes(bv)), open('st/fill_orig.pkl', 'wb'))
    def setf(n): fl[n >> 3] |= 1 << (n & 7)
    for name, items, rules in table():
        if name in keep: continue
        for i, n, k in items:
            if k < 5: [setf(moved(f, rules, lambda q: fl[q >> 3] >> (q & 7) & 1)) for f in range(i, i + n)]
            elif k == 5: [setf(170 + c) for c in range(i, i + n)]
            elif k < 12:
                for v in range(i, i + n): bv[v] = 5
            else: bv[i] = n
    g.write(FL, bytes(fl)); g.write(BV, bytes(bv)); print('written, kept', sorted(keep))
g.cont(); g.s.close()
