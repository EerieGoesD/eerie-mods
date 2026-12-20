# Split a big room where it narrows (a doorway or the mouth of a corridor): watershed on the distance from the
# room's edge, seeded at its wide places; parts are merged back while the opening between them is nearly as
# wide as the smaller part. Returns [cellset] per part.
import numpy as np
from scipy import ndimage
import heapq
def watershed(img, markers, mask):
    """Grow each marker over the mask, lowest img first (priority flood)."""
    lab = markers.copy()
    h = [(img[i, j], i, j) for i, j in zip(*np.nonzero(markers))]
    heapq.heapify(h)
    W, H = mask.shape
    while h:
        _, i, j = heapq.heappop(h)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if 0 <= a < W and 0 <= b < H and mask[a, b] and not lab[a, b]:
                lab[a, b] = lab[i, j]
                heapq.heappush(h, (img[a, b], a, b))
    return lab
def split(cellset, open_ratio=0.75, min_cells=600):
    cs = [tuple(c) for c in cellset]
    x0 = min(c[0] for c in cs) - 1; z0 = min(c[1] for c in cs) - 1
    g = np.zeros((max(c[0] for c in cs) - x0 + 2, max(c[1] for c in cs) - z0 + 2), bool)
    for c in cs: g[c[0] - x0, c[1] - z0] = True
    d = ndimage.distance_transform_edt(g)
    ds = ndimage.gaussian_filter(d, 1.5)
    peaks = (ds == ndimage.maximum_filter(ds, size=9)) & g & (d >= 3)
    markers, n = ndimage.label(peaks)
    lab = watershed(-ds, markers, mask=g)
    # merge parts across wide openings, and small parts into a neighbour
    while True:
        ids = [i for i in np.unique(lab) if i]
        size = {i: int((lab == i).sum()) for i in ids}
        peak = {i: float(d[lab == i].max()) for i in ids}
        best = None
        for a in ids:
            m = lab == a
            ring = ndimage.binary_dilation(m) & ~m & g
            for b in set(np.unique(lab[ring])) - {0, a}:
                if b < a: continue
                edge = ring & (lab == b)
                width = float(d[edge].max())
                ratio = width / min(peak[a], peak[b])
                small = min(size[a], size[b]) < min_cells
                if ratio >= open_ratio or small:
                    key = (0 if small else 1, -ratio)
                    if best is None or key < best[0]: best = (key, a, b)
        if not best: break
        lab[lab == best[2]] = best[1]
    return [[(int(i) + x0, int(j) + z0) for i, j in zip(*np.nonzero(lab == k))] for k in np.unique(lab) if k]
