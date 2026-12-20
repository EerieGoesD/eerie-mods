import json, sys
from PIL import Image, ImageDraw
from roommerge import merged
from roomsplit import split
from roommap import COLS
allr = json.load(open('rooms_all.json'))
m, k = sys.argv[1], int(sys.argv[2])
r = merged(allr[m])[k]
parts = split(r['cellset'])
print(m, k, [len(p) for p in parts])
xs = [c[0] for c in r['cellset']]; zs = [c[1] for c in r['cellset']]
x0, z0 = min(xs), min(zs); sc = max(1, 700 // max(max(xs) - x0 + 1, max(zs) - z0 + 1))
img = Image.new('RGB', ((max(xs) - x0 + 1) * sc, (max(zs) - z0 + 1) * sc), (30, 30, 30)); d = ImageDraw.Draw(img)
for n, p in enumerate(parts):
    for c in p:
        d.rectangle(((c[0] - x0) * sc, (c[1] - z0) * sc, (c[0] - x0) * sc + sc - 1, (c[1] - z0) * sc + sc - 1), fill=COLS[n % len(COLS)])
    cx = sum(c[0] for c in p) / len(p); cz = sum(c[1] for c in p) / len(p)
    d.text(((cx - x0) * sc, (cz - z0) * sc), str(n), fill=(0, 0, 0))
img.save('split_%s_%d.png' % (m, k))
