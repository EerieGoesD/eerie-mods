# Top-down picture of a level: each room in its own colour with its number, beans (dots in their colour),
# cards (magenta), and the names of notable placed things, for naming the rooms.
import json, sys, re
from PIL import Image, ImageDraw
from roommerge import merged, final
from roomassign import placements
STEP = 256
BORING = re.compile(r'Hub\dItem|Removed|LevelSetup|Stream|Camera|Sound|Light|Flame|Trigger|Messenger|Spark|Dummy|'
                    r'Block$|Target|Particle|Effect|Ambient|Fade|Torch|Candle|Water|Splash|Fog|Rain|Bat$|Moth|Noise')
COLS = [(230, 120, 120), (120, 200, 120), (120, 150, 240), (230, 200, 90), (200, 120, 220), (100, 210, 210),
        (240, 160, 80), (160, 160, 160), (180, 230, 120), (240, 120, 180), (120, 120, 200), (200, 200, 200),
        (150, 100, 60), (90, 160, 110), (210, 170, 210), (110, 190, 250), (250, 230, 150), (170, 120, 120)]
def draw(m, items, out):
    allr = json.load(open('rooms_all.json'))
    rooms = final(m, allr)
    xs = [c[0] for r in rooms for c in r['cellset']]; zs = [c[1] for r in rooms for c in r['cellset']]
    x0, z0, x1, z1 = min(xs) - 4, min(zs) - 4, max(xs) + 5, max(zs) + 5
    sc = max(1, min(1600 // (x1 - x0), 1600 // (z1 - z0)))
    img = Image.new('RGB', ((x1 - x0) * sc, (z1 - z0) * sc), (30, 30, 30)); d = ImageDraw.Draw(img)
    for k, r in enumerate(rooms):
        for c in r['cellset']:
            X, Z = (c[0] - x0) * sc, (c[1] - z0) * sc
            d.rectangle((X, Z, X + sc - 1, Z + sc - 1), fill=COLS[k % len(COLS)])
    P = lambda x, z: ((x / STEP - x0) * sc, (z / STEP - z0) * sc)
    for s, x, y, z in placements(m):
        if BORING.search(s): continue
        X, Z = P(x, z); d.rectangle((X - 2, Z - 2, X + 2, Z + 2), fill=(0, 0, 0)); d.text((X + 3, Z - 5), s[:22], fill=(0, 0, 0))
    bc = [(255, 255, 0), (40, 120, 255), (0, 200, 0), (255, 0, 0)]
    for it in items:
        if it[5] is None: continue
        X, Z = P(it[5], it[7])
        col = (255, 0, 255) if it[0] == 'card' else bc[it[1]]
        d.ellipse((X - 4, Z - 4, X + 4, Z + 4), fill=col, outline=(0, 0, 0))
    for k, r in enumerate(rooms):
        cx = sum(c[0] for c in r['cellset']) / len(r['cellset']); cz = sum(c[1] for c in r['cellset']) / len(r['cellset'])
        X, Z = (cx - x0) * sc, (cz - z0) * sc
        d.rectangle((X - 14, Z - 10, X + 14, Z + 10), fill=(255, 255, 255)); d.text((X - 10, Z - 6), 'r%02d' % k, fill=(0, 0, 0))
    img.save(out)
if __name__ == '__main__':
    ri = json.load(open('collection/room_items.json'))
    for m in sys.argv[1:] or ri:
        draw(m, ri[m]['items'], 'rmap_%s.png' % m); print(m)
