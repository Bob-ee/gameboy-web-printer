import numpy as np, rv
from shapely.geometry import box, Point
body, lid = rv.design('backpack3-body.stl'), rv.design('backpack3-lid.stl')
bx0 = -40.85 + 1.8 + 0.3
for z in (14.45, 3.6, 0.95, 27.0, 21.9):
    b, l = rv.section(body, 2, z), rv.section(lid, 2, z)      # axes (x, y)
    c = rv.Canvas(-44, 44, 24, 92, 14, flipv=False, title='plan at z = %.2f (x right = link side, y down), looking at the back; body grey, lid red' % z)
    c.poly(b, (70, 70, 80, 255)); c.poly(l, (200, 50, 50, 255))
    if z == 14.45:
        c.poly(box(-38.25, 41.1 - 12.25, 39.65, 41.1 + 12.25), (150, 200, 60, 110)); c.poly(box(bx0, 59.7, bx0 + 48.4, 61.3), (30, 90, 180, 200)); c.poly(box(bx0 - 1.6, 61.3, bx0 + 5.7, 64.5), (120, 120, 120, 200))
        c.poly(box(35.25 - 4, 53.55, 35.25 + 4, 83.35), (160, 160, 160, 170)); c.poly(box(bx0 + 30, 61.3, bx0 + 48.4, 64.4), (90, 130, 200, 150))
    c.line([(-38.95, 24), (-38.95, 92)], fill=(120, 80, 200)); c.line([(38.95, 24), (38.95, 92)], fill=(120, 80, 200))
    c.save('P_z%05.2f.png' % z)
for y in (58.0, 41.1, 63.0, 75.0):
    b, l = rv.section(body, 1, y), rv.section(lid, 1, y)      # axes (x, z)
    c = rv.Canvas(-44, 44, -8, 32, 14, title='section at y = %.1f (x right = link side, z up = out of the back)' % y)
    c.poly(b, (70, 70, 80, 255)); c.poly(l, (200, 50, 50, 255)); c.save('Q_y%04.1f.png' % y)
