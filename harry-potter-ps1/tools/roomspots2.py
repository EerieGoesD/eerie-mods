# A second standing spot per room for a clearer screenshot: the floor cell farthest from the room's edge.
# Writes room_spots2.json {map: [[x, y, z]]}.
import json, numpy as np
from scipy.ndimage import distance_transform_edt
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
        cs = [tuple(c) for c in r['cellset']]
        x0 = min(c[0] for c in cs) - 1; z0 = min(c[1] for c in cs) - 1
        g = np.zeros((max(c[0] for c in cs) - x0 + 2, max(c[1] for c in cs) - z0 + 2), bool)
        for c in cs: g[c[0] - x0, c[1] - z0] = True
        d = distance_transform_edt(g)
        i, j = np.unravel_index(d.argmax(), d.shape)
        c = (int(i) + x0, int(j) + z0)
        spots.append([c[0] * STEP + STEP // 2, int(floor[c][0]), c[1] * STEP + STEP // 2])
    out[m] = spots
json.dump(out, open('room_spots2.json', 'w'))
print('ok')
