"""Fit-test prints for the Game Boy-side enclosure. Run: .venv/bin/python enclosure/fit_tests.py
All sizes in mm. Measurements come from README.md."""
import os
import trimesh
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stl')

def extrude(shape, h, z=0.0):
    m = trimesh.creation.extrude_polygon(shape, h)
    m.apply_translation((0, 0, z))
    return m

def save(name, parts):
    m = parts[0] if len(parts) == 1 else trimesh.boolean.union(parts, engine='manifold')
    assert m.is_watertight, name
    m.export(os.path.join(OUT, name))
    print(f'{name}: {m.extents.round(1)} mm, watertight, {m.volume / 1000:.1f} cm3')

# 1. Battery ring gauge: three rings, 1 / 2 / 3 nubs = tight / middle / loose.
BATTERY_D = 24.5
rings, holes = [], []
for i, clearance in enumerate((0.3, 0.5, 0.8)):
    d = BATTERY_D + clearance
    cx = i * (d + 3.0)
    rings.append(Point(cx, 0).buffer(d / 2 + 2.0, 64))
    holes.append(Point(cx, 0).buffer(d / 2, 64))
    for n in range(i + 1):
        rings.append(box(cx - 1 + (n - i / 2) * 4, d / 2 + 1.5, cx + 1 + (n - i / 2) * 4, d / 2 + 4))
save('fit-battery-rings.stl', [extrude(unary_union(rings).difference(unary_union(holes)), 8)])

# 2. ESP32 tray: board drops in pins-down, USB-C end pokes out of the notch.
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8
C, WALL, FLOOR = 0.3, 1.6, 1.2
inner = box(-C, -C, BOARD_L + C, BOARD_W + C)
outer = inner.buffer(WALL, join_style=2)
notch = box(-C - WALL - 1, BOARD_W / 2 - 6.5, 0, BOARD_W / 2 + 6.5)   # 13 mm wide for the USB-C plug
save('fit-esp32-tray.stl', [extrude(outer, FLOOR),
                            extrude(outer.difference(inner), 6.0, FLOOR),
                            extrude(outer.difference(inner).difference(notch), BOARD_H - 6.0 + 0.4, FLOOR + 6.0)])

# 3. Game Boy Color clip: snaps around the body just below the volume wheel (about 53-63 mm from the top).
#    Cross-section from the laser scan: 78.1 wide, about 25.0 thick there, back corners tapered.
HALF_W, THICK = 78.1 / 2 + 0.3, 25.0 + 0.4
ARM, BASE, HOOK = 2.0, 2.4, 2.35
half = [(0, -BASE), (HALF_W + ARM, -BASE), (HALF_W + ARM, THICK + 2.4), (HALF_W + ARM - 1.2, THICK + 2.4),
        (HALF_W - HOOK, THICK + 0.7), (HALF_W - HOOK, THICK), (HALF_W, THICK), (HALF_W, 4.0), (HALF_W - 4.85, 0), (0, 0)]
profile = Polygon(half + [(-x, y) for x, y in reversed(half)])
save('fit-gbc-clip.stl', [extrude(profile, 10)])
