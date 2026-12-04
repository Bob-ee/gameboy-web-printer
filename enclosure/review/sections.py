import numpy as np, rv
from shapely.geometry import Point, box
body, lid = rv.design('backpack3-body.stl'), rv.design('backpack3-lid.stl')
print('body design bounds', body.bounds.round(2).tolist(), 'vol', round(body.volume)); print('lid design bounds', lid.bounds.round(2).tolist(), 'vol', round(lid.volume))
Y, Z = rv.Y_AX, rv.Z_AX
bat = Point(Y, Z).buffer(12.25, 64)
def standins(x):
    s = []
    if -38.25 <= x <= 39.65: s.append(('battery', bat, (150, 200, 60, 150)))
    bx0 = -40.85 + 1.8 + 0.3
    if bx0 <= x <= bx0 + 48.4:
        pcb = box(Y + 18.6, Z - 12.95, Y + 20.2, Z + 12.95)
        s.append(('pcb', pcb, (30, 90, 180, 170)))
        if bx0 + 1 <= x <= bx0 + 47.4:
            for sg in (1, -1):
                s.append(('hdr', box(Y + 16.06, Z + sg * 11.43 - 1.27, Y + 18.6, Z + sg * 11.43 + 1.27), (20, 20, 20, 170)))   # header plastic 2.54 high
                s.append(('pin', box(Y + 10.1, Z + sg * 11.43 - 0.32, Y + 18.6, Z + sg * 11.43 + 0.32), (200, 160, 30, 255)))
        s.append(('parts', box(Y + 20.2, Z - 10.5, Y + 22.9, Z + 10.5), (90, 130, 200, 120)))
    if 35.25 - 6.5 <= x <= 35.25 + 6.5:
        s.append(('plug', box(Y + 12.45, Z - 6.5, Y + 42.25, Z + 6.5), (160, 160, 160, 150)))
    return s
for x in (-40.0, -39.3, -37.0, -34.25, -25.75, -10.0, 0.0, 9.5, 12.0, 20.0, 27.7, 30.0, 35.25, 39.9, 40.5):
    b, l = rv.section(body, 0, x), rv.section(lid, 0, x)
    c = rv.Canvas(24, 92, -8, 32, 16, title='x = %+.2f  (y right = down the console, z up = out of the back); body grey, lid red' % x)
    c.poly(b, (70, 70, 80, 255)); c.poly(l, (200, 50, 50, 255))
    for nm, g, col in standins(x): c.poly(g, col, outline=(0, 0, 0, 120))
    c.line([(24, -3), (92, -3)], fill=(120, 80, 200), width=1); c.text(25, -3.1, 'flat back (3 mm velcro)', fill=(120, 80, 200), size=11)
    c.save('S_x%+06.2f.png' % x)
    print('x %+.2f body area %.1f lid area %.1f overlap %.3f' % (x, b.area, l.area, b.intersection(l).area))
