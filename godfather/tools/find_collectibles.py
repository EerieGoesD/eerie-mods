"""Find every film reel and safe placed in The Godfather (PS2, SLUS-21385).

Run on the Deck after unpack_all.py has filled /home/deck/gf_work/chunks.
Writes collectibles.json: {"film_reels": [[x,y,z],...], "safes": [[x,y,z],...]}.

Film reel: an "item" entity (type 0x4ecfbe13) whose item kind is 49, or any
record with the reel model id 3d716d4c x3 followed by its placement matrix.
Safe: a "RewardDestructible" entity (type 0x3fb43b57) whose reward points to
the safe id ending 7cc8e54d ba6e284a 9ddd963f. Some entity lists are not found
by walking GmiS blocks, so both kinds are also found by pattern, and the
position comes from the entity's CSystemCommands part (type 0xb390b11a),
matrix + 0x30.
"""
import glob, json, math, re, struct, sys

CHUNKS = sys.argv[1] if len(sys.argv) > 1 else "/home/deck/gf_work/chunks"
ITEM, REWARD, CSYS = 0x4ecfbe13, 0x3fb43b57, 0xb390b11a
REEL_MODEL = bytes.fromhex("3d716d4c") * 3
SAFE_ID = bytes.fromhex("7cc8e54dba6e284a9ddd963f")


def si(d, i):
    return struct.unpack_from("<i", d, i)[0] if 0 <= i <= len(d) - 4 else 0


def u32(d, i):
    return struct.unpack_from("<I", d, i)[0]


def back(d, i):
    s = si(d, i)
    return i + s if -0x100000 < s < 0 else None


def entity_pos(d, comp):
    """Positions of every entity that lists the part at comp. Identical parts
    are stored once and shared, so one item part can belong to several reels."""
    out = []
    for j in range(0, len(d) - 4, 4):
        if j != comp and back(d, j) == comp:
            k = j
            while back(d, k - 4) is not None:
                k -= 4
            q = k
            while back(d, q) is not None:
                p = back(d, q)
                if u32(d, p) == CSYS:
                    m = back(d, p + 8)
                    if m is not None:
                        out.append([round(v, 3) for v in struct.unpack_from("<3f", d, m + 0x30)])
                q += 4
    return out


def add(lst, pos):
    if isinstance(pos, list) and pos and isinstance(pos[0], list):
        for p in pos:
            add(lst, p)
        return
    if pos and all(abs(v) < 10000 for v in pos) and not any(math.dist(pos, p) < 0.5 for p in lst):
        lst.append(pos)


reels, safes = [], []
for fn in sorted(glob.glob(CHUNKS + "/*.bin")):
    d = open(fn, "rb").read()
    # reels by model record: [0][1e0f22f7 x3][0][3d716d4c x3][3x4 rotation][pos]
    for m in re.finditer(re.escape(REEL_MODEL), d):
        h = m.start() - 4
        if h + 0x4C <= len(d):
            add(reels, [round(v, 3) for v in struct.unpack_from("<3f", d, h + 0x40)])
    # reels by item kind 49
    for m in re.finditer(re.escape(struct.pack("<I", ITEM)), d):
        c = m.start()
        if c % 4 == 0 and c + 0x1C <= len(d) and u32(d, c + 0x18) == 49:
            add(reels, entity_pos(d, c))
    # safes
    for m in re.finditer(re.escape(struct.pack("<I", REWARD)), d):
        c = m.start()
        if c % 4:
            continue
        r = back(d, c + 8)
        if r is not None and d[r + 4:r + 16] == SAFE_ID:
            add(safes, entity_pos(d, c))

print("film reels", len(reels), "safes", len(safes))
json.dump({"film_reels": reels, "safes": safes}, open("collectibles.json", "w"), indent=1)
