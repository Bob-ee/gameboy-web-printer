import numpy as np, rv
from shapely.geometry import box, Point
body, lid = rv.design('backpack3-body.stl'), rv.design('backpack3-lid.stl')
for x in (-37.0, -20.0, 0.0, 20.0, 27.7, 35.25, 40.0):
    B, L = rv.section(body, 0, x), rv.section(lid, 0, x)
    if L.is_empty: continue
    out = []
    for c in (0.06, 0.11, 0.16, 0.26, 0.31):
        out.append('<=%.2f: %.1f mm' % (c - .01, L.exterior.intersection(B.buffer(c)).length if L.geom_type == 'Polygon' else L.boundary.intersection(B.buffer(c)).length))
    print('x %+.1f: min dist %.3f; lid boundary length within clearance  ' % (x, B.distance(L)) + ', '.join(out))
# where are the 0.05 interfaces at x = 0
B, L = rv.section(body, 0, 0.0), rv.section(lid, 0, 0.0)
near = L.boundary.intersection(B.buffer(0.06))
for g in getattr(near, 'geoms', [near]):
    if g.length > 0.2: print('  0.05-interface at x=0: y %.2f..%.2f  z %.2f..%.2f  length %.2f' % (g.bounds[0], g.bounds[2], g.bounds[1], g.bounds[3], g.length))
# x-direction clearances (plan sections)
for z in (14.45, 27.0, 28.0, 0.95, 24.0):
    B, L = rv.section(body, 2, z), rv.section(lid, 2, z)
    print('plan z=%.2f: min body-lid distance %.3f' % (z, B.distance(L)))
# outer corner radius actually in the mesh: fit a circle to the lid's outer boundary between roof and face at x=0
import numpy as np
L0 = rv.section(lid, 0, 0.0); pts = np.array(L0.exterior.coords)
sel = pts[(pts[:, 0] > 63.75) & (pts[:, 1] > 26.35) & ((pts[:, 0] < 66.69) | (pts[:, 1] < 29.29)) & (pts[:, 1] < 29.299) & (pts[:, 0] < 66.699)]
A = np.c_[2 * sel, np.ones(len(sel))]; sol = np.linalg.lstsq(A, (sel ** 2).sum(1), rcond=None)[0]
print('roof/face corner: %d vertices, fitted R = %.2f, centre (%.2f, %.2f), residual %.3f' % (len(sel), np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2), sol[0], sol[1], np.abs(np.hypot(*(sel - sol[:2]).T) - np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2)).max()))
# toe tip
toe = pts[(pts[:, 0] > 66.8) & (pts[:, 1] < 6)]; print('toe outline pts (y,z):', np.round(toe, 2).tolist())
# end roundings from the y=58 and y=41.1 sections
for y in (58.0, 41.1, 75.0):
    Bq, Lq = rv.section(body, 1, y), rv.section(lid, 1, y)
    for nm, g in (('body', Bq), ('lid', Lq)):
        if g.is_empty: continue
        for q in getattr(g, 'geoms', [g]):
            p = np.array(q.exterior.coords)
            for tag, s in (('-x top', (p[:, 0] < -37.5) & (p[:, 1] > 24)), ('+x top', (p[:, 0] > 38.5) & (p[:, 1] > 24)), ('+x fin', (p[:, 0] > 38.5) & (p[:, 1] > 18) & (p[:, 1] < 24))):
                if s.sum() > 2: print('  y=%.1f %s %s corner pts (x,z): %s' % (y, nm, tag, np.round(p[s], 2).tolist()))
