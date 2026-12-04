import numpy as np, rv
from shapely.geometry import box
body, lid = rv.design('backpack3-body.stl'), rv.design('backpack3-lid.stl')
def zoom(x, y0, y1, z0, z1, sc, name, title):
    b, l = rv.section(body, 0, x).intersection(box(y0, z0, y1, z1)), rv.section(lid, 0, x).intersection(box(y0, z0, y1, z1))
    c = rv.Canvas(y0, y1, z0, z1, sc, title=title)
    # 0.5 mm grid
    for u in np.arange(y0, y1, 0.5): c.line([(u, z0), (u, z1)], fill=(0, 0, 0, 18))
    for v in np.arange(z0, z1, 0.5): c.line([(y0, v), (y1, v)], fill=(0, 0, 0, 18))
    c.poly(b, (70, 70, 80, 255)); c.poly(l, (200, 50, 50, 255)); c.save(name)
    return b, l
b, l = zoom(0.0, 46.5, 53.5, 26.0, 30.0, 150, 'Z1_snap_x0.png', 'snap at x=0: 0.5 mm grid (y right, z up)')
print('snap: lid bounds', np.round(l.bounds, 3), 'body bounds', np.round(b.bounds, 3))
print('  min distance body-lid in window: %.3f' % b.distance(l))
b, l = zoom(0.0, 61.5, 71.0, -2.5, 4.0, 110, 'Z2_foot_x0.png', 'foot ridge / groove at x=0: 0.5 mm grid')
print('foot: min distance body-lid %.3f' % b.distance(l))
# measure gaps numerically: probe lines
from shapely.geometry import LineString
def spans(g, p0, p1):
    li = g.intersection(LineString([p0, p1]))
    out = []
    for s in getattr(li, 'geoms', [li]):
        if s.is_empty or s.geom_type != 'LineString': continue
        cs = np.array(s.coords); out.append((cs[0].round(3).tolist(), cs[-1].round(3).tolist()))
    return out
B, L = rv.section(body, 0, 0.0), rv.section(lid, 0, 0.0)
print('vertical probe y=49.0 (through nose): body', spans(B, (49.0, 20), (49.0, 31)), 'lid', spans(L, (49.0, 20), (49.0, 31)))
print('vertical probe y=49.75 (bead): body', spans(B, (49.75, 20), (49.75, 31)), 'lid', spans(L, (49.75, 20), (49.75, 31)))
print('vertical probe y=52 : body', spans(B, (52, 20), (52, 31)), 'lid', spans(L, (52, 20), (52, 31)))
print('horizontal probe z=28.0: body', spans(B, (40, 28.0), (70, 28.0)), 'lid', spans(L, (40, 28.0), (70, 28.0)))
print('horizontal probe z=28.9: body', spans(B, (40, 28.9), (70, 28.9)), 'lid', spans(L, (40, 28.9), (70, 28.9)))
for z in (0.3, 0.6, 0.95, 1.3, 1.5, 2.0, 2.3):
    print('horizontal probe z=%.2f: body' % z, spans(B, (55, z), (72, z)), 'lid', spans(L, (55, z), (72, z)))
for y in (64.3, 64.6, 64.8, 65.0, 65.5):
    print('vertical probe y=%.2f: body' % y, spans(B, (y, -4), (y, 6)), 'lid', spans(L, (y, -4), (y, 6)))
