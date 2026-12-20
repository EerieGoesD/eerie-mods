# The Collection table by room: each area of areas.py split into the rooms its beans and cards stand in
# (room_items.json, from roomassign.py), with the names in roomnames.py, and the seeds Current Location uses to tell
# the room Harry is in (room_seeds.json, from roomseeds.py).
import json, os, re
from areas import AREAS, table, runs
from roomnames import NAMES, ONE_NAME

HERE = os.path.dirname(os.path.abspath(__file__))

def expand(items):
    out = set()
    for i, n, kind in items:
        if kind >= 12:
            out.add((kind, i, n))
        else:
            out |= {(kind, i + k) for k in range(n)}
    return out

def room_table():
    """areas: [(area name, [(room name, items, rules)])], only rooms with something in them, in name order;
    maps: [((level, map), room names, seeds [x, z, y, index into room names])]."""
    ri = json.load(open(os.path.join(HERE, 'room_items.json')))
    seeds = json.load(open(os.path.join(HERE, 'room_seeds.json')))
    old = {name: (items, rules) for name, items, rules in table()}
    areas, maps = [], []
    for aname, amaps, cards, packets, nests in AREAS:
        groups = {}
        for m in amaps:
            names = NAMES[m]
            assert len(names) == len(ri[m]['rooms']), m
            for g in names:
                groups.setdefault(g, [])
            for kind, colour, idx, n, room in (it[:5] for it in ri[m]['items']):
                groups[names[room]].append((kind, colour, idx, n))
        rooms = []
        natural = lambda g: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', g)]
        for g, its in sorted(groups.items(), key=lambda gi: natural(gi[0])):
            items = []
            for c in range(4):
                items += [(f, n, c) for f, n in runs(sorted(i for k, col, i, _ in its if k == 'bean' and col == c))]
            items += [(f, n, 5) for f, n in runs(sorted(i for k, _, i, _ in its if k == 'card'))]
            for c in range(4):
                items += [(b, n, 8 + c) for b, n in runs(sorted(i for k, col, i, _ in its if k == 'packet' and col == c))]
            items += [(b, n, 12 + col) for k, col, b, n in its if k == 'nest']
            if items:
                rooms.append((g, items, old[aname][1]))
        if aname in old:
            assert expand(old[aname][0]) == expand([i for _, items, _ in rooms for i in items]), aname
            areas.append((aname, rooms))
        else:
            assert not rooms, aname
        for m in amaps:
            if m in ONE_NAME:
                continue
            uniq = list(dict.fromkeys(NAMES[m]))
            maps.append(((int(m[1]), int(m[3])), uniq, [[x, z, y, uniq.index(NAMES[m][r])] for x, z, y, r in seeds[m]]))
    return areas, maps

if __name__ == '__main__':
    areas, maps = room_table()
    for a, rooms in areas:
        print(a)
        for r, items, rules in rooms:
            print('   %-24s' % r, items)
