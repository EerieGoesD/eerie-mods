# Merge the small floor pieces into the room next to them, then list each room's 4096-unit tiles.
import json, math, sys
sys.path.insert(0, 'collection')
from areas import AREAS
STEP = 256
def merged(rs, big=400, near=8):
    bigs = [r for r in rs if r['cells'] >= big] or [max(rs, key=lambda r: r['cells'])]
    out = [dict(r, parts=[r['id']], cellset=[tuple(c) for c in r['cellset']]) for r in bigs]
    for r in rs:
        if r in bigs: continue
        cs = [tuple(c) for c in r['cellset']]
        best = None
        for o in out:
            oc = o['cellset']
            # distance between the two pieces' boxes, in cells
            bx0, bz0, bx1, bz1 = [v // STEP for v in o['box']]
            d = min(max(bx0 - c[0], 0, c[0] - bx1) + max(bz0 - c[1], 0, c[1] - bz1) for c in cs)
            if best is None or d < best[0]: best = (d, o)
        if best and best[0] <= near:
            best[1]['cellset'] += cs; best[1]['parts'].append(r['id']); best[1]['cells'] += r['cells']
        elif r['cells'] >= 100:
            out.append(dict(r, parts=[r['id']], cellset=cs))
    for o in out:
        o['tiles'] = sorted(set((c[0] * STEP >> 12, c[1] * STEP >> 12) for c in o['cellset']))
    return out
# long connected stretches of floor that are several rooms joined by open doorways: split where the floor narrows
SPLIT = {'L1M1': [0], 'L4M1': [2, 3, 4]}
def final(m, allr, min_cells=600):
    """The rooms of level file m: merged pieces, with the SPLIT ones cut into parts (in the same place in the list)."""
    from roomsplit import split
    out = []
    for k, r in enumerate(merged(allr[m])):
        if k not in SPLIT.get(m, ()):
            out.append(r); continue
        parts = split(r['cellset'], min_cells=min_cells)
        # a part too small that touches no other part goes to the part with the nearest cell
        big = [p for p in parts if len(p) >= min_cells]
        for p in parts:
            if len(p) < min_cells:
                q = min(big, key=lambda q: min(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a in p[:50] for b in q))
                q += p
        for p in big:
            xs = [c[0] for c in p]; zs = [c[1] for c in p]
            out.append(dict(r, cells=len(p), cellset=p, split_of=k,
                            box=[min(xs) * STEP, min(zs) * STEP, (max(xs) + 1) * STEP, (max(zs) + 1) * STEP],
                            tiles=sorted(set((c[0] * STEP >> 12, c[1] * STEP >> 12) for c in p))))
    return out
if __name__ == '__main__':
    allr = json.load(open('rooms_all.json'))
    maps = [m for _, ms, *_ in AREAS for m in ms]
    res = {}
    for m in maps:
        rs = final(m, allr)
        owner = {}
        clash = 0
        for k, r in enumerate(rs):
            for t in r['tiles']:
                if t in owner and owner[t] != k: clash += 1
                owner.setdefault(t, k)
        res[m] = [{k2: v for k2, v in r.items() if k2 != 'cellset'} for r in rs]
        print(m, len(rs), 'rooms', [r['cells'] for r in rs], 'tiles shared', clash)
    json.dump(res, open('rooms_merged.json', 'w'))
