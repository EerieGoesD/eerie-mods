# Put every collectible of the item areas in a room (rooms.py pieces merged by roommerge.py), by its position.
# Writes room_items.json: {map: {'rooms': [{cells, mid, box, heights}], 'items': [[kind, index, count, room]]}}
# kind: 'bean' (colour, flag), 'card' (card number), 'packet' (colour, byte var), 'nest' (colour, byte var, beans).
import json, os, re, struct, bisect, sys
sys.path.insert(0, 'collection')
from areas import AREAS, BEAN, load_allocs
from topmap import load, raster
from roommerge import merged, final
from placements import chunks, find_table, strat_names
STEP = 256
# cards a scripted event gives (no card is placed): where that event stands. Which giver gives which card is the
# giver's last parameter (1-3 for the gnomes, 0-2 for the box puzzles); card 2 is the troll, 15 the wall blocks.
SCRIPTED = {'L8M3': {2: (35506, 5120, 109680)},
            'L8M2': {3: (49826, 1024, 25927), 4: (49929, 1024, 63100), 5: (50878, 1024, 99143)},
            'L8M1': {6: (101123, 9216, 42379), 7: (100937, 9216, 87429), 8: (68328, 9216, 124287)},
            'L8M4': {15: (182713, 5120, 21062)},
            'L3M3': {9: (53334, 7782, 72536)}}
def placements(m):
    d = open('wad/T1L%sM%03d.WAD' % (m[1], int(m[3])), 'rb').read()
    lo, sz = chunks(d)['XSPD']; a, n = find_table(d, lo, lo + sz)
    names = strat_names(d, lo, lo + sz); pos = [p - lo for p, _ in names]
    out = []
    for i in range(n):
        b = a + i * 0x40
        x, y, z = struct.unpack_from('<iii', d, b + 8); code = struct.unpack_from('<I', d, b + 0x18)[0]
        j = bisect.bisect_right(pos, code) - 1
        out.append((names[j][1] if j >= 0 else '?', x, y, z))
    return out
def room_finder(m, rooms):
    ram = load('st/%s.bin' % m)
    ws, floor, walls = raster(ram, STEP)
    cellroom = {}
    for k, r in enumerate(rooms):
        for c in r['cellset']:
            cellroom[tuple(c)] = k
    def find(x, y, z):
        cx, cz = x // STEP, z // STEP
        best = None
        for dx in range(-40, 41):
            for dz in range(-40, 41):
                c = (cx + dx, cz + dz)
                if c not in cellroom: continue
                h = floor[c][0]
                dh = y - h if y is not None else 0
                # items float above their floor; a floor above the item counts as far
                cost = (dx * dx + dz * dz) * 1.0 + (0 if -600 <= dh <= 4096 else 400 + abs(dh) / 256)
                if best is None or cost < best[0]: best = (cost, cellroom[c])
        if best:
            return best[1]
        # nothing near (a bean placed off the floor): the room with the nearest floor
        return cellroom[min(cellroom, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cz) ** 2)]
    return find, floor
if __name__ == '__main__':
    allr = json.load(open('rooms_all.json'))
    al = load_allocs()
    sb = json.load(open('survey_bytes.json'))
    cardpos = json.load(open('cardpos.json'))
    out = {}
    for name, maps, cards, packets, nests in AREAS:
        for m in maps:
            rooms = final(m, allr)
            find, floor = room_finder(m, rooms)
            pl = placements(m)
            ybyxz = {(x, z): y for s, x, y, z in pl}
            items = []
            for flag, strat, x, z in al.get(m, []):
                if strat in BEAN:
                    y = ybyxz.get((x, z))
                    items.append(['bean', BEAN[strat], flag, 1, find(x, y, z), x, y, z])
            byte_pos = {b: (x, z) for b, s, x, z in sb.get('user_' + m, [])}
            for c, bvs in packets:
                for b in bvs:
                    x, z = byte_pos[b]; y = ybyxz.get((x, z))
                    items.append(['packet', c, b, 1, find(x, y, z), x, y, z])
            for c, lst in nests:
                for b, n in lst:
                    x, z = byte_pos[b]; y = ybyxz.get((x, z))
                    items.append(['nest', c, b, n, find(x, y, z), x, y, z])
            for cd in cards:
                p = [(x, y, z) for s, x, y, z in cardpos.get(m, []) if s == 'WizardCard%d' % cd]
                if not p and cd in SCRIPTED.get(m, {}): p = [SCRIPTED[m][cd]]
                items.append(['card', 0, cd, 1, find(*p[0]) if p else None] + (list(p[0]) if p else [None] * 3))
            out[m] = {'area': name, 'rooms': [{k: v for k, v in r.items() if k != 'cellset'} for r in rooms], 'items': items}
            per = {}
            for it in items: per.setdefault(it[4], []).append(it[0][0] + str(it[2]))
            print(m, name, {k: len(v) for k, v in per.items()}, [it for it in items if it[4] is None][:5])
    json.dump(out, open('collection/room_items.json', 'w'))
