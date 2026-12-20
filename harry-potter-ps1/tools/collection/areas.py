# Every collectible of Harry Potter and the Philosopher's Stone (PS1, SLUS-01417), by the area the player
# picks it up in. Made from the allocation logs (alloclog.py over every map of the test copy): each object's own
# save flag, or its byte var for bean packets and horklump nests. Cards are flag 170+N.
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
YELLOW, BLUE, GREEN, RED = 0, 1, 2, 3
BEAN = {'Hub1Item': YELLOW, 'Hub2Item': BLUE, 'Hub3Item': GREEN, 'Hub4Item': RED}

# (name on screen, maps whose placed beans it holds, cards, packets (colour, byte vars),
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

# Flag numbers are handed out in placement order when an area loads, so a thing that takes more or fewer numbers
# at some points in the story moves every number after it. Found by loading every area in the test copy with
# different saves (survey_state.py, survey_mapflags.py, bisect_own.py; check_shifts.py checks the rules):
#   Hedwig's feathers (HedwigFeatherCounter) take one number each until their mission is done (story flag 1 set);
#   the two StudentBoys in Flipendo Lesson take one number once their own first flag is set, more while it is clear.
# alloc_all.json (the test copy's save: story flag 1 set) is the base. alloc_feathers.json has the user's save
# (story flag 1 clear, Flipendo Lesson's own flags clear); survey_mapflags.json has the user's story flags with each
# area's own flags all set (_1) or all clear (_0).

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

def spans(log):
    """{(x, z, strat): (number, how many numbers it took)}; None for the last one."""
    return {(x, z, s): (f, log[i + 1][0] - f if i + 1 < len(log) else None) for i, (f, s, x, z) in enumerate(log)}

def shift_rules(al):
    """{map: [(T, inc, flag, value, moves)]}, sorted by T: walking the rules in order, every base number >= T is inc
    higher when the save's flag has that value. With moves set, the flag is itself a base number of this area and
    is moved by the rules before it first."""
    feath = json.load(open(os.path.join(HERE, '..', 'alloc_feathers.json')))
    mf = json.load(open(os.path.join(HERE, '..', 'survey_mapflags.json')))
    out = {}
    for m, base in al.items():
        bnum = {(x, z, s): f for f, s, x, z in base}
        bsp = spans(base)
        rules = []
        log = feath.get(m, [])
        for i, (f, s, x, z) in enumerate(log):
            if (x, z, s) in bnum:
                continue
            assert s == 'HedwigFeatherCounter', (m, s)
            # one number each (the allocator hands out one per call and a feather calls it once)
            nxt = [bnum[(xx, zz, ss)] for ff, ss, xx, zz in log[i + 1:] if (xx, zz, ss) in bnum]
            if nxt:
                rules.append((nxt[0], 1, 1, 0, 0))
        if m + '_0' in mf:
            clear, done = spans(mf[m + '_0']), spans(mf[m + '_1'])
            for k, (f, sp) in bsp.items():
                if k not in clear or clear[k][1] is None or clear[k][1] == done[k][1]:
                    continue
                assert k[2] == 'StudentBoy', (m, k)
                c, d = clear[k][1], done[k][1]
                if sp == d:
                    rules.append((f + 1, c - d, f, 0, 1))
                else:
                    assert sp == c, (m, k)
                    rules.append((f + 1, d - c, f, 1, 1))
        if rules:
            merged = {}
            for t, inc, f, v, mv in rules:
                merged[(t, f, v, mv)] = merged.get((t, f, v, mv), 0) + inc
            rules = [(t, inc, f, v, mv) for (t, f, v, mv), inc in merged.items()]
            rules.sort(key=lambda r: (r[0], -r[4]))
            # a moved flag must not sit between another rule's T and its own T
            for t, inc, f, v, mv in rules:
                assert not mv or not any(f < t2 < t for t2, *_ in rules), (m, t)
            out[m] = rules
    return out

def moved(n, rules, flag):
    """The number base number n has in a save whose flags flag(k) gives (what flag_now in build.py works out)."""
    acc = 0
    for t, inc, f, v, mv in rules:
        if t > n:
            break
        if flag(f + acc if mv else f) == v:
            acc += inc
    return n + acc

def table():
    """[(name, [(index, count, kind)], rules)]. kind 0-3 bean flags of that colour, 5 cards (index = card number),
    8+c bean packets (byte vars, 5 beans each), 12+c horklump nest (one byte var, count = its beans).
    Chocolate frogs are not listed (the user only collects beans and cards)."""
    al = load_allocs()
    rules = shift_rules(al)
    used = set()
    out = []
    for name, maps, cards, packets, nests in AREAS:
        items = []
        for m in maps:
            used.add(m)
            beans = {c: [] for c in range(4)}
            for flag, strat, x, z in al.get(m, []):
                if strat in BEAN:
                    beans[BEAN[strat]].append(flag)
            for c in range(4):
                items += [(f, n, c) for f, n in runs(beans[c])]
        items += [(f, n, 5) for f, n in runs(cards)]
        for c, bvs in packets:
            items += [(b, n, 8 + c) for b, n in runs(bvs)]
        for c, lst in nests:
            items += [(b, n, 12 + c) for b, n in lst]
        if items:
            assert len(maps) == 1 or not any(m in rules for m in maps)
            out.append((name, items, [r for m in maps for r in rules.get(m, [])]))
    # every map with beans must be in some area
    for m, v in al.items():
        if any(s in BEAN for _, s, _, _ in v):
            assert m in used, m
    return out

if __name__ == '__main__':
    t = table()
    tot = [0] * 16
    for name, items, rl in t:
        print('%-20s' % name, items, rl)
        for i, n, k in items:
            if k < 8: tot[k] += n
            elif k < 12: tot[k - 8] += 5 * n
            else: tot[k - 12] += n
    print('yellow %d blue %d green %d red %d cards %d' % (*tot[:4], tot[5]))
