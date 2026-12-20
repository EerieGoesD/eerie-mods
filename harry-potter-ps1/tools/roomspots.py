# One standing spot per room: the floor cell nearest the room's centre whose 5x5 neighbours are all floor of that
# room at the same height (so Harry lands on floor, away from walls). Writes room_spots.json {map: [[x, y, z]]}.
import json
from topmap import load, raster
from roommerge import merged, final
STEP = 256
allr = json.load(open('rooms_all.json'))
out = {}
for m in json.load(open('rooms_merged.json')):
    ram = load('st/%s.bin' % m)
    ws, floor, walls = raster(ram, STEP)
    spots = []
    for r in final(m, allr):
        cs = set(map(tuple, r['cellset']))
        cx = sum(c[0] for c in cs) / len(cs); cz = sum(c[1] for c in cs) / len(cs)
        best = None
        for c in cs:
            h = floor[c][0]
            ok = all((c[0] + dx, c[1] + dz) in cs and abs(floor[(c[0] + dx, c[1] + dz)][0] - h) < 64
                     for dx in range(-2, 3) for dz in range(-2, 3))
            d = (c[0] - cx) ** 2 + (c[1] - cz) ** 2 + (0 if ok else 1e9)
            if best is None or d < best[0]: best = (d, c, h)
        _, c, h = best
        spots.append([c[0] * STEP + STEP // 2, h, c[1] * STEP + STEP // 2])
    out[m] = spots
    print(m, len(spots))
json.dump(out, open('room_spots.json', 'w'))
