import numpy as np, rv, trimesh
from shapely.geometry import box, Point, LineString
from fit import H, SRC, HF
# ---- 1. chirality of the raw body STL from its own features ----
body = rv.raw('backpack3-body.stl'); mb = rv.man(body)
n, a, c = body.face_normals, body.area_faces, body.triangles_center
best = []
for k in range(3):
    for s in (1, -1):
        sel = n[:, k] * s > 0.9999
        lev = np.round(c[sel][:, k], 2)
        for v in np.unique(lev):
            best.append((a[sel][lev == v].sum(), 'XYZ'[k], s, v))
best.sort(reverse=True); print('raw body: largest flat outer faces (area mm2, axis, normal sign, level):', [(round(b[0]), b[1], b[2], float(b[3])) for b in best[:4]])
s40 = rv.polys(mb.slice(40.0)); big = max(getattr(s40, 'geoms', [s40]), key=lambda g: g.area)
hole = max(big.interiors, key=lambda r: abs(__import__('shapely').geometry.Polygon(r).area)) if len(big.interiors) else None
from shapely.geometry import Polygon
if hole is not None:
    hp = Polygon(hole); print('raw body slice z=40: bore centre (X %.2f, Y %.2f), equivalent dia %.2f; section bounds %s' % (hp.centroid.x, hp.centroid.y, 2 * np.sqrt(hp.area / np.pi), np.round(s40.bounds, 2)))
else:
    print('slice at 40: no closed hole; bounds', np.round(s40.bounds, 2))
print('  slice areas: z=1.0 %.0f (closed cap end)  z=81 %.0f (open end)' % (rv.polys(mb.slice(1.0)).area, rv.polys(mb.slice(81.0)).area))
print('  => link side (open bore end) = +Z_stl; up (pocket -> bar) = +X_stl if bore centre X > mid; out of the back = opposite of velcro-face normal. Z x X = +Y. Right-handed iff out = +Y.')
# ---- 2. bore measurements in design frame ----
bd = rv.design('backpack3-body.stl'); ld = rv.design('backpack3-lid.stl')
for x in (-39.5, -38.0, -35.0, -30.5, -29.5, 0.0, 19.0, 20.5, 27.0, 30.0, 40.0):
    s = rv.section(bd, 0, x)
    ray = [LineString([(41.1, 14.45), (41.1 + 30 * np.cos(t), 14.45 + 30 * np.sin(t))]) for t in np.radians([90, 180, 270, 200, 135])]
    rr = []
    for r in ray:
        i = r.intersection(s)
        rr.append(Point(41.1, 14.45).distance(i) if not i.is_empty else np.nan)
    print('x %+.1f: free radius from the bore axis towards top/cart-side/floor/others: %s' % (x, np.round(rr, 2)))
# ---- 3. pad statistics with an honest mask ----
lo = np.load(rv.HERE + '/lo.npy'); g = 0.25; xs = -44 + (np.arange(lo.shape[1]) + .5) * g; ys = 20 + (np.arange(lo.shape[0]) + .5) * g
X, Y = np.meshgrid(xs, ys)
i = np.floor((X + 40) / .5).astype(int); j = np.floor(Y / .5).astype(int); ok = (i >= 0) & (i < 160)
cons = np.full(X.shape, np.nan); cons[ok] = H[j[ok], i[ok]] - HF
pad = np.isfinite(lo) & (np.abs(lo) < 0.02) & (np.abs(X) < 32) & (Y < 59)
cp = cons[pad]
print('velcro face: %.0f mm2, x %.2f..%.2f, y %.2f..%.2f; console under it rel. flat level: mean %+.2f, min %+.2f, max %+.2f; within +-0.15: %.0f%%; deeper than -0.15 (label recesses): %.0f mm2' % (pad.sum() * g * g, X[pad].min() - g / 2, X[pad].max() + g / 2, Y[pad].min() - g / 2, Y[pad].max() + g / 2, cp.mean(), cp.min(), cp.max(), (np.abs(cp) <= .15).mean() * 100, (cp < -.15).sum() * g * g))
# ---- 4. the ends that overhang the console, link port, switch, wheel ----
foot = np.isfinite(lo)
for nm, xr, yr in (('link port (+x, y 28..38.5)', (36.0, 41.0), (27.2, 38.5)), ('volume wheel (+x, y 43.5..52)', (36.0, 41.0), (43.5, 52.0)), ('power switch (-x, y 29.5..43)', (-41.0, -36.0), (29.5, 43.0))):
    sel = foot & (X > xr[0]) & (X < xr[1]) & (Y > yr[0]) & (Y < yr[1])
    cols = sorted(set(np.round(X[sel], 3)))
    out = []
    for xc in cols[::3]:
        s2 = sel & (np.abs(X - xc) < 1e-3)
        out.append('x %+.2f: pack underside %.1f rel flat back, console %s' % (xc, np.nanmin(lo[s2]) + 3, ('%.1f' % np.nanmax(cons[s2])) if np.isfinite(cons[s2]).any() else 'none (beyond edge / opening)'))
    print(nm + ':\n   ' + '\n   '.join(out))
# ---- 5. AA door ----
door = foot & (np.abs(X) < 30) & (Y > 73)
gap = lo - (cons - 3)
print('over the door footprint (x +-30, y > 73): %.0f mm2 of pack, x %.2f..%.2f, y to %.2f; gap min %.2f; swing limit %.1f deg about y=73 (%.1f deg if the door is 0.5 mm prouder than estimated)' % (door.sum() * g * g, X[door].min() - g / 2, X[door].max() + g / 2, Y[door].max() + g / 2, np.nanmin(gap[door]), np.degrees(np.arctan(gap[door] / np.maximum(Y[door] - 73, .25))).min(), np.degrees(np.arctan((gap[door] - .5) / np.maximum(Y[door] - 73, .25))).min()))
print('pod (everything except the fin, x < 26.5) reaches y = %.2f' % (Y[foot & (X < 26.5)].max() + g / 2))
# ---- 6. fin bay inside dimensions ----
for z in (14.45,):
    L = rv.section(ld, 2, z)
    for yq in (70.0, 80.0):
        i = LineString([(20, yq), (45, yq)]).intersection(L); print('fin at z=%.2f y=%.0f: lid material along x:' % (z, yq), [np.round(np.array(s.coords)[:, 0], 2).tolist() for s in getattr(i, 'geoms', [i]) if not s.is_empty])
    i = LineString([(35.25, 50), (35.25, 95)]).intersection(L); print('fin at x=35.25: lid material along y:', [np.round(np.array(s.coords)[:, 1], 2).tolist() for s in getattr(i, 'geoms', [i]) if not s.is_empty])
# ---- 7. masses and peel ----
print('volumes: body %.1f cm3, lid %.1f cm3' % (bd.volume / 1000, ld.volume / 1000))
