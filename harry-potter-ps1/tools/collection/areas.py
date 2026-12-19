# Every collectible of Harry Potter and the Philosopher's Stone (PS1, SLUS-01417), by the area the player
# picks it up in. Made from the allocation logs (alloclog.py over every map of the test copy): each object's own
# save flag, or its byte var for bean packets and horklump nests. Cards are flag 170+N.
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
YELLOW, BLUE, GREEN, RED = 0, 1, 2, 3
BEAN = {'Hub1Item': YELLOW, 'Hub2Item': BLUE, 'Hub3Item': GREEN, 'Hub4Item': RED}

# (name on screen, maps whose placed beans and frogs it holds, cards, packets (colour, byte vars),
#  horklump nests (colour, [(byte var, beans)]))
AREAS = [
    ('Castle Halls',       ['L1M1'], [1], [], []),
    ('Great Hall',         ['L3M8'], [], [], []),
    ('Hedwig Rescue',      ['L1M2'], [], [], []),
    ('Flying Lesson',      ['L1M3'], [], [], []),
    ('Charms Class',       ['L1M4'], [10], [], []),
    ('Charms Bookcase',    ['L8M3'], [2], [], []),
    ('Portrait Passage',   ['L1M5'], [17], [], []),
    ('Flipendo Lesson',    ['L1M8'], [], [], []),
    ('Common Room',        ['L1M9'], [], [], []),
    ('Greenhouses',        ['L2M1'], [], [], []),
    ('Bottom of the Well', ['L3M3'], [9], [], []),
    ('Hogwarts Grounds',   ['L2M2'], [16], [(BLUE, [209])], []),
    ('Grounds Secret Doors', ['L8M2'], [3, 4, 5], [], []),
    ('Sloth Brain Cave',   ['L2M3'], [], [], [(BLUE, [(228, 5), (229, 4), (232, 4), (233, 4)])]),
    ('Broomstick Chase',   ['L2M5'], [], [], []),
    ('Fire Seeds Cave',    ['L2M6'], [], [(BLUE, [248])], []),
    ('Dungeons',           ['L3M1'], [], [(GREEN, [285, 286, 287, 288, 289])], []),
    ('Dungeon Curses',     ['L3M2'], [], [(GREEN, [309, 310])], []),
    ('Dungeon Bookcases',  ['L8M1'], [6, 7, 8], [], []),
    ('Upper Castle',       ['L4M1'], [], [], []),
    ('Upper Bookcase',     ['L8M4'], [15], [], []),
    ('Forbidden Corridor', ['L4M2'], [], [], []),
    ('Troll Chase',        ['L4M4'], [], [], []),
    ('Gringotts',          ['L7M1'], [11, 12, 13], [], []),
    ('Forbidden Forest',   ['L6M5'], [14], [], []),
    ('Wizard Chess',       ['L4M8'], [], [], []),
    ('Potion Riddle',      ['L4M9'], [], [], []),
    ('Mirror Chamber',     ['L4M3'], [], [], []),
]

# Maps with nothing to collect, named for the Current Location line (from what each map holds and says)
OTHER_MAPS = {
    'L1M0': 'Credits', 'L1M6': "Malfoy's Challenge", 'L1M7': 'Story', 'L2M4': "Hagrid's Hut",
    'L2M7': 'Quidditch Match', 'L2M8': 'Quidditch Match', 'L2M9': 'Quidditch Match',
    'L3M4': 'Potions Class', 'L3M5': 'Quidditch Training', 'L4M5': "Fluffy's Room", 'L4M6': "Devil's Snare",
    'L4M7': 'Flying Keys', 'L6M1': 'Diagon Alley', 'L6M2': 'Ollivanders', 'L6M3': 'Owl Shop',
    'L6M4': 'Diagon Alley Shop', 'L6M6': 'Forbidden Forest', 'L7M2': 'Mine Carts', 'L7M3': 'Mine Carts',
    'L7M4': 'Mine Carts', 'L9M1': 'Quidditch Match', 'L9M2': 'Quidditch Match', 'L9M3': 'Quidditch Match',
    'L9M4': 'Quidditch Match', 'L9M5': 'Quidditch Match', 'L9M6': 'Quidditch Match',
}

def locations():
    """{(level, map): name} for every level file on the disc."""
    out = {}
    for name, maps, *_ in AREAS:
        for m in maps:
            out[(int(m[1]), int(m[3]))] = name
    for m, name in OTHER_MAPS.items():
        out[(int(m[1]), int(m[3]))] = name
    return out

def load_allocs():
    a = json.load(open(os.path.join(HERE, '..', 'alloc_all.json')))
    a.update(json.load(open(os.path.join(HERE, '..', 'alloc_18.json'))))
    return a

def runs(nums):
    """[(first, count)] for runs of consecutive numbers."""
    out = []
    for n in sorted(nums):
        if out and out[-1][0] + out[-1][1] == n:
            out[-1][1] += 1
        else:
            out.append([n, 1])
    return [tuple(x) for x in out]

def table():
    """[(name, [(index, count, kind)])]. kind 0-3 bean flags of that colour, 4 frog flags, 5 cards (index = card
    number), 8+c bean packets (byte vars, 5 beans each), 12+c horklump nest (one byte var, count = its beans)."""
    al = load_allocs()
    used = set()
    out = []
    for name, maps, cards, packets, nests in AREAS:
        items = []
        for m in maps:
            used.add(m)
            beans = {c: [] for c in range(4)}
            frogs = []
            for flag, strat, x, z in al.get(m, []):
                if strat in BEAN:
                    beans[BEAN[strat]].append(flag)
                elif strat == 'ChocolateFrog':
                    frogs.append(flag)
            for c in range(4):
                items += [(f, n, c) for f, n in runs(beans[c])]
            items += [(f, n, 4) for f, n in runs(frogs)]
        items += [(f, n, 5) for f, n in runs(cards)]
        for c, bvs in packets:
            items += [(b, n, 8 + c) for b, n in runs(bvs)]
        for c, lst in nests:
            items += [(b, n, 12 + c) for b, n in lst]
        if items:
            out.append((name, items))
    # every map with beans or frogs must be in some area
    for m, v in al.items():
        if any(s in BEAN or s == 'ChocolateFrog' for _, s, _, _ in v):
            assert m in used, m
    return out

if __name__ == '__main__':
    t = table()
    tot = [0] * 16
    for name, items in t:
        print('%-20s' % name, items)
        for i, n, k in items:
            if k < 8: tot[k] += n
            elif k < 12: tot[k - 8] += 5 * n
            else: tot[k - 12] += n
    print('yellow %d blue %d green %d red %d frogs %d cards %d' % tuple(tot[:6]))
