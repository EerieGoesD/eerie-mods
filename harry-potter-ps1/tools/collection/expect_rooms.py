# What the Collection screen should show, worked out in Python the way the patch does: from a 2 MB RAM dump of
# the game (python expect_rooms.py ram.bin), or from the test copy (python expect_rooms.py live).
import sys, struct, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from areas import moved, locations
from roomtable import room_table
from build import ROWS
B = 0x81184

def screen(ram):
    flags = ram[B + 0x14F5:B + 0x14F5 + 0x200]; bvars = ram[B + 0x12D9:B + 0x12D9 + 0x200]
    flag = lambda n: flags[n >> 3] >> (n & 7) & 1
    bv = lambda n: max(0, (bvars[n] ^ 0x80) - 0x80)
    areas, maps = room_table()
    # the pause screen's bean counts: collected and total of each colour (x4096); a full colour is not counted
    got = struct.unpack_from('<4i', ram, B + 0x1668); need = struct.unpack_from('<4i', ram, 0x7CACC)
    full = [need[c] > 0 and got[c] >= need[c] for c in range(4)]
    lines, tot, onpage = [], [sum(max(0, need[c] - got[c]) for c in range(4)) >> 12, 0], 0
    for aname, rooms in areas:
        hdr = False
        for rname, items, rules in rooms:
            beans, cards = 0, 0
            for i, n, k in items:
                if k == 5: cards += sum(1 - flag(170 + c) for c in range(i, i + n))
                elif full[k % 4]: continue
                elif k < 4: beans += sum(1 - flag(moved(f, rules, flag)) for f in range(i, i + n))
                elif k < 12: beans += sum(max(0, 5 - bv(v)) for v in range(i, i + n))
                else: beans += max(0, n - bv(i))
            if not beans and not cards: continue
            tot[1] += cards
            if onpage == ROWS: onpage = 0
            if not hdr:
                if onpage == ROWS - 1: lines.append(None); onpage = 0
                lines.append(aname); onpage += 1; hdr = True
            elif onpage == 0:
                lines.append(aname); onpage += 1
            lines.append(('  ' + rname, beans, cards)); onpage += 1
    # Current Location
    name = ram[0x79148:0x79158].split(b'\0')[0].decode()
    lv, mp = int(name[3]), int(name[7])
    loc = locations().get((lv, mp))
    for (l, m), names, seeds in maps:
        if (l, m) == (lv, mp):
            h = struct.unpack_from('<I', ram, 0x78a14)[0]
            if 0 < h < 0x200000:
                x, y, z = (v >> 8 for v in struct.unpack_from('<iii', ram, h + 0x34))
                def cost(s):
                    dy = max(abs(y - s[2]) - 4, 0)
                    return (x - s[0]) ** 2 + (z - s[1]) ** 2 + (8 * dy) ** 2
                loc = names[min(seeds, key=cost)[3]]
    return lines, tot, loc, name

if __name__ == '__main__':
    if sys.argv[1] == 'live':
        sys.path.insert(0, os.path.join(HERE, '..'))
        from gdb import GDB
        g = GDB(timeout=30); g.cmd('?'); ram = g.read(0x80000000, 0x200000); g.cont(); g.s.close()
    else:
        ram = open(sys.argv[1], 'rb').read()
    lines, tot, loc, name = screen(ram)
    print(name, 'Current Location:', loc)
    for p in range(0, max(len(lines), 1), ROWS):
        print('--- page %d/%d' % (p // ROWS + 1, (len(lines) + ROWS - 1) // ROWS))
        for l in lines[p:p + ROWS]:
            print('' if l is None else l if isinstance(l, str) else '%-26s %-4s %s' % (l[0], l[1] or '', l[2] or ''))
        print('%-26s %-4s %s' % ('Total Left', *tot))
