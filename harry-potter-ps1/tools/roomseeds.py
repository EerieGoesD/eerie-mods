# Rooms as seed points for the patch's "which room is Harry in": the room of the nearest seed, where
# cost = dx*dx + dz*dz + (8 * dy)^2 in 256-unit steps, dy = height difference beyond 4 steps (1024: a jump).
# Seeds are added where a floor cell would get the wrong room, until no floor cell does (cells within 3 steps of
# another room's floor may go either way).
# Writes room_seeds.json {map: [[x, z, y, room]]} (256-unit steps, y signed).
import json, numpy as np
from topmap import load, raster
from roommerge import merged, final
STEP = 256
def cost(sx, sz, sy, x, z, y):
    dy = np.maximum(np.abs(y - sy) - 4, 0)
    return (x - sx) ** 2 + (z - sz) ** 2 + (8 * dy) ** 2
def seeds_of(m, allr, spots):
    ram = load('st/%s.bin' % m)
    ws, floor, walls = raster(ram, STEP)
    rooms = final(m, allr)
    X, Z, Y, R = [], [], [], []
    for k, r in enumerate(rooms):
        for c in r['cellset']:
            X.append(c[0]); Z.append(c[1]); Y.append(int(floor[tuple(c)][0]) // 256); R.append(k)
    # cells within 3 steps of another room's floor (where a split room's parts meet) may go either way
    owner = {(x, z): r for x, z, r in zip(X, Z, R)}
    edge = np.array([any(owner.get((x + dx, z + dz), r) != r for dx in range(-3, 4) for dz in range(-3, 4))
                     for x, z, r in zip(X, Z, R)])
    X, Z, Y, R = map(np.array, (X, Z, Y, R))
    seeds = [[s[0] // STEP, s[2] // STEP, s[1] // 256, k] for k, s in enumerate(spots)]
    while True:
        S = np.array(seeds)
        C = np.stack([cost(sx, sz, sy, X, Z, Y) for sx, sz, sy, _ in S])
        got = S[C.argmin(0), 3]
        bad = np.nonzero((got != R) & ~edge)[0]
        if len(bad) == 0:
            return seeds
        # the wrong cell farthest from any seed of its own room
        own = np.array([C[S[:, 3] == R[i], i].min() for i in bad])
        i = bad[own.argmax()]
        seeds.append([int(X[i]), int(Z[i]), int(Y[i]), int(R[i])])
if __name__ == '__main__':
    allr = json.load(open('rooms_all.json'))
    spots = json.load(open('room_spots.json'))
    res = {}
    for m in json.load(open('rooms_merged.json')):
        res[m] = seeds_of(m, allr, spots[m])
        print(m, len(spots[m]), len(res[m]), flush=True)
    print('total', sum(len(v) for v in res.values()))
    json.dump(res, open('collection/room_seeds.json', 'w'))
