# Rooms of each level file: the floor (topmap.raster) split into pieces that touch (8 neighbours, 256-unit cells).
# Each piece is one room the player can walk around in; level files join them with doors that load or move you.
import json, sys, glob, re, os
from topmap import load, raster
def rooms_of(path, step=256):
    ram = load(path)
    ws, floor, walls = raster(ram, step)
    seen = {}; comps = []
    for c in sorted(floor):
        if c in seen: continue
        stack = [c]; seen[c] = len(comps); cells = []
        while stack:
            p = stack.pop(); cells.append(p)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = (p[0] + dx, p[1] + dz)
                    if q in floor and q not in seen:
                        seen[q] = len(comps); stack.append(q)
        comps.append(cells)
    out = []
    for k, cells in enumerate(comps):
        xs = [c[0] for c in cells]; zs = [c[1] for c in cells]
        hs = sorted(set(floor[c][0] for c in cells))
        insts = sorted(set(floor[c][1] for c in cells))
        cx = sum(xs) / len(xs); cz = sum(zs) / len(zs)
        # a floor cell near the middle, for putting Harry there
        mid = min(cells, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cz) ** 2)
        out.append({'id': k, 'cells': len(cells), 'box': [min(xs) * step, min(zs) * step, (max(xs) + 1) * step, (max(zs) + 1) * step],
                    'heights': [hs[0], hs[-1]], 'mid': [mid[0] * step + step // 2, floor[mid][0], mid[1] * step + step // 2],
                    'insts': insts, 'cellset': [list(c) for c in cells]})
    return out
if __name__ == '__main__':
    res = {}
    for f in sorted(glob.glob('st/L*M*.bin')):
        m = re.search(r'(L\dM\d)', f).group(1)
        rs = rooms_of(f)
        res[m] = rs
        print(m, len(rs), [r['cells'] for r in rs])
    json.dump(res, open('rooms_all.json', 'w'))
