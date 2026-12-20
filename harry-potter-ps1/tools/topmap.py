# Draw a top-down map of a level from a RAM dump with the level loaded (world collision struct found from its
# fixed pointer). Floors coloured by height, walls black, plus labelled spots. Also usable as a library.
import struct, sys, math
from PIL import Image, ImageDraw, ImageFont
def load(path):
    ram = open(path, 'rb').read()[:0x200000]
    return ram
def W(ram, a): return struct.unpack_from('<I', ram, a & 0x1fffff)[0]
def world(ram, wptr, mptr):
    n = W(ram, wptr); inst = W(ram, wptr + 0x3c); i2m = W(ram, wptr + 0x4c)
    out = []
    for i in range(n):
        o = (inst & 0x1fffff) + i * 24
        rot = struct.unpack_from('<h', ram, o + 2)[0]
        x, y, z = struct.unpack_from('<iii', ram, o + 8)
        m = W(ram, i2m + 4 * i)
        rec = (mptr & 0x1fffff) + m * 0x68
        c = struct.unpack_from('<3H', ram, rec + 0x5c); pp = W(ram, rec + 0x64)
        polys = []
        for k in range(sum(c)):
            b = ram[(pp & 0x1fffff) + 32 * k:(pp & 0x1fffff) + 32 * k + 32]
            pl = struct.unpack_from('<bbbxh', b, 2)
            edges = [struct.unpack_from('<bbbxh', b, 8 + 6 * e) for e in range(4)]
            polys.append((pl, edges))
        out.append((i, rot, x, y, z, m, polys))
    return out
def rotp(rot, lx, lz):
    a = (rot & 0xfff) / 4096 * 2 * math.pi
    c, s = round(math.cos(a)), round(math.sin(a))
    return lx * c + lz * s, -lx * s + lz * c
def inside(edges, lx, ly, lz, tol=24):
    for nx, ny, nz, d in edges:
        if nx == ny == nz == 0: continue
        if (nx * lx + ny * ly + nz * lz) / 127 < d - tol: return False
    return True
def raster(ram, step=128, rotsign=1):
    wptr = W(ram, 0x78ac4); mptr = W(ram, 0x78acc)
    ws = world(ram, wptr, mptr)
    floor = {}; walls = set(); tile_of = {}
    for i, rot, x, y, z, m, polys in ws:
        for lx in range(-2048 + step // 2, 2048, step):
            for lz in range(-2048 + step // 2, 2048, step):
                for (nx, ny, nz, d), edges in polys:
                    if ny > 100:
                        if inside(edges, lx, d, lz):
                            wx, wz = rotp(rotsign * rot, lx, lz)
                            key = ((x + wx) // step, (z + wz) // step)
                            h = y + d
                            if key not in floor or h > floor[key][0]:
                                floor[key] = (h, i)
                    elif ny == 0 and (nx or nz):
                        dist = (nx * lx + nz * lz) / 127 - d
                        if abs(dist) <= step * 0.6:
                            hedges = [e for e in edges if e[1] == 0]
                            if inside(hedges, lx, 0, lz, tol=step):
                                wx, wz = rotp(rotsign * rot, lx, lz)
                                walls.add(((x + wx) // step, (z + wz) // step, y))
    return ws, floor, walls
def draw(ram, out, marks=(), step=128, rotsign=1, ylo=None, yhi=None):
    ws, floor, walls = raster(ram, step, rotsign)
    N = 131072 // step
    img = Image.new('RGB', (N, N), (40, 40, 40)); px = img.load()
    hs = sorted(set(h for h, i in floor.values()))
    for (gx, gz), (h, i) in floor.items():
        if ylo is not None and not (ylo <= h < yhi): continue
        if 0 <= gx < N and 0 <= gz < N:
            t = (hs.index(h) * 97) % 255
            px[gx, gz] = (80 + t // 2, 120 + (t * 3) % 120, 200 - t // 2)
    for gx, gz, y in walls:
        if ylo is not None and not (ylo - 4096 <= y < yhi): continue
        if 0 <= gx < N and 0 <= gz < N: px[gx, gz] = (0, 0, 0)
    img = img.resize((N * 2, N * 2), Image.NEAREST)
    d = ImageDraw.Draw(img)
    for x, z, label, col in marks:
        X, Z = x // step * 2, z // step * 2
        d.ellipse((X - 4, Z - 4, X + 4, Z + 4), fill=col)
        d.text((X + 5, Z - 6), label, fill=col)
    img.save(out)
    return ws, floor, walls
if __name__ == '__main__':
    ram = load(sys.argv[1])
    draw(ram, sys.argv[2], rotsign=int(sys.argv[3]) if len(sys.argv) > 3 else 1)
