# Text summary per room: size, floor heights, beans/cards in it, and the placed objects standing in it.
import json, sys, re, collections
from roomassign import placements, room_finder
from roommerge import merged, final
from roommap import BORING
allr = json.load(open('rooms_all.json')); ri = json.load(open('collection/room_items.json'))
for m in sys.argv[1:]:
    rooms = final(m, allr); find, floor = room_finder(m, rooms)
    objs = collections.defaultdict(collections.Counter)
    for s, x, y, z in placements(m):
        if BORING.search(s) or s in ('?', 'Door', 'Doorway', 'RespawnPoint', 'CamControl'): continue
        objs[find(x, y, z)][s] += 1
    print('==', m, ri[m]['area'])
    for k, r in enumerate(rooms):
        its = [it for it in ri[m]['items'] if it[4] == k]
        b = sum(it[3] * (5 if it[0] == 'packet' else 1) for it in its if it[0] != 'card'); c = sum(1 for it in its if it[0] == 'card')
        print(' r%02d %5d cells h %s  beans %d cards %d |' % (k, r['cells'], r['heights'], b, c),
              ', '.join('%s%s' % (s, '' if n == 1 else 'x%d' % n) for s, n in objs[k].most_common(12)))
