"""Independent placement of the exported STLs on the scanned back. Own rasteriser (lower envelope on a 0.25 mm grid)."""
import numpy as np, rv, json, sys
from PIL import Image
H = np.load(rv.ENC + '/gbc-back-heightmap.npy').astype(float); SRC = np.load(rv.ENC + '/gbc-back-heightmap-source.npy')
HF = json.load(open(rv.ENC + '/gbc-back-heightmap.json'))['flat_back_level_mm']
g = 0.25; gx0, gx1, gy0, gy1 = -44.0, 44.0, 20.0, 95.0
nx, ny = int((gx1 - gx0) / g), int((gy1 - gy0) / g)
def lower(m):
    lo = np.full((ny, nx), np.inf); T = m.triangles
    for t in T:
        x, y, z = t[:, 0], t[:, 1], t[:, 2]
        i0, i1 = int(np.ceil((x.min() - gx0) / g - .5)), int(np.floor((x.max() - gx0) / g - .5))
        j0, j1 = int(np.ceil((y.min() - gy0) / g - .5)), int(np.floor((y.max() - gy0) / g - .5))
        if i1 < i0 or j1 < j0: continue
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-12: continue
        px, py = np.meshgrid(gx0 + (np.arange(i0, i1 + 1) + .5) * g, gy0 + (np.arange(j0, j1 + 1) + .5) * g)
        a = ((y[1] - y[2]) * (px - x[2]) + (x[2] - x[1]) * (py - y[2])) / den
        b = ((y[2] - y[0]) * (px - x[2]) + (x[0] - x[2]) * (py - y[2])) / den
        c = 1 - a - b; ok = (a >= -1e-9) & (b >= -1e-9) & (c >= -1e-9)
        zz = np.where(ok, a * z[0] + b * z[1] + c * z[2], np.inf)
        sl = lo[j0:j1 + 1, i0:i1 + 1]; np.minimum(sl, zz, out=sl)
    return lo
if __name__ == '__main__':
    body, lid = rv.design('backpack3-body.stl'), rv.design('backpack3-lid.stl')
    lob, lol = lower(body), lower(lid); lo = np.minimum(lob, lol)
    np.save(rv.HERE + '/lower_env.npy', np.stack([lob, lol]))
    print('done', np.isfinite(lo).sum() * g * g)
