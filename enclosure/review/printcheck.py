"""Layer-by-layer printability of the RAW STLs as exported (z = print height). 0.2 mm layers.
For each layer: new area that has nothing under it (beyond a 0.3 mm overhang allowance ~ 56 deg at 0.2 layers), then
whether that area can be bridged (a straight line through the point, in the best single direction per patch, reaches supported
material at both ends) or is a true cantilever."""
import numpy as np, rv, sys
from shapely.geometry import box
from shapely import affinity
from PIL import Image
LH = 0.2
def analyse(name, tag):
    m = rv.raw(name); mm = rv.man(m)
    zmax = m.bounds[1][2]
    prev = None; rows = []; worst = []
    for k in range(int(zmax / LH)):
        z = (k + 0.5) * LH
        s = rv.polys(mm.slice(z))
        if prev is not None and not s.is_empty:
            un = s.difference(prev.buffer(0.3))
            un = un.buffer(-0.15).buffer(0.15)          # ignore slivers narrower than 0.3
            if un.area > 1.0:
                sup = s.difference(un)
                for g in getattr(un, 'geoms', [un]):
                    if g.area < 1.0: continue
                    # raster test of bridgeability
                    x0, y0, x1, y1 = g.bounds
                    best = 0; bestspan = 0
                    pts = np.array([(x, y) for x in np.arange(x0 + .25, x1, .5) for y in np.arange(y0 + .25, y1, .5)])
                    from shapely import contains_xy
                    pts = pts[contains_xy(g, pts[:, 0], pts[:, 1])]
                    if len(pts) == 0: continue
                    gb = g.buffer(0.2)
                    for th in np.radians(np.arange(0, 180, 15)):
                        d = np.array([np.cos(th), np.sin(th)]); ok = np.zeros(len(pts), bool); span = np.zeros(len(pts))
                        ends = []
                        for sg in (1, -1):
                            reach = np.full(len(pts), np.inf)
                            alive = np.ones(len(pts), bool)
                            for t in np.arange(0.23, 45, 0.23):
                                q = pts + sg * t * d
                                ins = contains_xy(sup, q[:, 0], q[:, 1]); inu = contains_xy(gb, q[:, 0], q[:, 1])
                                hit = alive & ins
                                reach[hit] = t; alive &= ~ins & inu
                                if not alive.any(): break
                            ends.append(reach)
                        ok = np.isfinite(ends[0]) & np.isfinite(ends[1]); sp = np.where(ok, ends[0] + ends[1], 0)
                        if ok.mean() > best: best, bestspan = ok.mean(), sp.max()
                    rows.append((z, g.area, best, bestspan, np.round(g.bounds, 1).tolist()))
        prev = s
    print('==', name)
    tot_c = 0
    for z, a, b, sp, bd in rows:
        if a >= 3:
            print('  z %6.2f  unsupported %6.1f mm2  bridgeable %3.0f%% (longest span %4.1f)  cantilever %6.1f mm2  bounds(stl x0,y0,x1,y1) %s' % (z, a, b * 100, sp, a * (1 - b), bd))
        tot_c += a * (1 - b)
    print('  total unsupported %.0f mm2 in %d patches; of which not bridgeable %.0f mm2' % (sum(r[1] for r in rows), len(rows), tot_c))
    # first-layer contact
    s0 = rv.polys(mm.slice(0.1)); print('  first layer (z=0.1): area %.0f mm2, bounds %s, height %.1f -> height/min footprint %.1f' % (s0.area, np.round(s0.bounds, 1).tolist(), zmax, zmax / min(s0.bounds[2] - s0.bounds[0], s0.bounds[3] - s0.bounds[1])))
    return rows
for n in ('backpack3-body.stl', 'backpack3-lid.stl', 'backpack3-feel-test.stl'):
    analyse(n, n)
