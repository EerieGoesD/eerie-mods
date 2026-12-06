"""Find every film reel and safe placed in The Godfather (PS2, SLUS-21385).

Run on the Deck after unpack_all.py has filled /home/deck/gf_work/chunks.
Writes collectibles.json:
  {"film_reels": [{"pos": [x,y,z], "id": "<16-byte entity id hex>"}, ...],
   "safes":      [{"pos": [x,y,z], "key": <u32 table key>}, ...]}

Film reel: an "item" entity (type 0x4ecfbe13) whose item kind is 49. When
picked up, its entity id is added to the sorted list at *0x59973C (+0x10 array,
+0x14 count, 24-byte entries: 16-byte id, tag 0x137726b7, value pointer).

Safe: a "RewardDestructible" entity (type 0x3fb43b57) whose reward points to
the safe id ending 7cc8e54d ba6e284a 9ddd963f. Its "Destructible" part
(type 0x0a7039c8) holds, right after the values 3.0f and 16, a pointer to a
16-byte id; word0 + word1 of that id is the safe's key in the game's object
table (24-byte records [hdr][key][key][x][z][flags]); flags bit 0x10000000
is set once the safe is cracked.

Identical parts are stored once and shared, so one part can belong to several
entities; every entity listing a part is followed. Position comes from the
entity's CSystemCommands part (type 0xb390b11a), matrix + 0x30.
"""
import glob, json, math, re, struct, sys

CHUNKS = sys.argv[1] if len(sys.argv) > 1 else "/home/deck/gf_work/chunks"
ITEM, REWARD, CSYS, DEST = 0x4ecfbe13, 0x3fb43b57, 0xb390b11a, 0x0a7039c8
SAFE_ID = bytes.fromhex("7cc8e54dba6e284a9ddd963f")
THREE_SIXTEEN = bytes.fromhex("0000404010000000")


def si(d, i):
    return struct.unpack_from("<i", d, i)[0] if 0 <= i <= len(d) - 4 else 0


def u32(d, i):
    return struct.unpack_from("<I", d, i)[0]


def back(d, i):
    s = si(d, i)
    return i + s if -0x100000 < s < 0 else None


def safe_key(d, p):
    for k in range(p + 8, p + 0x30, 4):
        if d[k:k + 8] == THREE_SIXTEEN:
            ip = back(d, k + 8)
            return (u32(d, ip) + u32(d, ip + 4)) & 0xFFFFFFFF if ip is not None else None
    return None


def entities_with(d, comp):
    """Every entity that lists the part at comp: (pos, entity id, {type: part})."""
    out = []
    for j in range(0, len(d) - 4, 4):
        if j != comp and back(d, j) == comp:
            k = j
            while back(d, k - 4) is not None:
                k -= 4
            ip = back(d, k - 8)
            eid = d[ip:ip + 16].hex() if ip is not None else None
            parts, pos = {}, None
            q = k
            while back(d, q) is not None:
                p = back(d, q)
                t = u32(d, p)
                parts.setdefault(t, p)
                if t == CSYS:
                    m = back(d, p + 8)
                    if m is not None:
                        pos = [round(v, 3) for v in struct.unpack_from("<3f", d, m + 0x30)]
                q += 4
            if pos and all(abs(v) < 10000 for v in pos):
                out.append((pos, eid, parts))
    return out


def add(lst, rec):
    if not any(math.dist(rec["pos"], r["pos"]) < 0.5 for r in lst):
        lst.append(rec)


reels, safes = [], []
for fn in sorted(glob.glob(CHUNKS + "/*.bin")):
    d = open(fn, "rb").read()
    for m in re.finditer(re.escape(struct.pack("<I", ITEM)), d):
        c = m.start()
        if c % 4 == 0 and c + 0x1C <= len(d) and u32(d, c + 0x18) == 49:
            for pos, eid, _ in entities_with(d, c):
                add(reels, {"pos": pos, "id": eid})
    for m in re.finditer(re.escape(struct.pack("<I", REWARD)), d):
        c = m.start()
        if c % 4:
            continue
        r = back(d, c + 8)
        if r is not None and d[r + 4:r + 16] == SAFE_ID:
            for pos, _, parts in entities_with(d, c):
                if DEST in parts:
                    add(safes, {"pos": pos, "key": safe_key(d, parts[DEST])})

print("film reels", len(reels), "with id", len({r["id"] for r in reels if r["id"]}))
print("safes", len(safes), "with key", len({s["key"] for s in safes if s["key"] is not None}))
json.dump({"film_reels": reels, "safes": safes}, open("collectibles.json", "w"), indent=1)
