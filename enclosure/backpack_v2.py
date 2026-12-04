"""Backpack v2: battery BAR across the flat zone + thin tilted board shelf below it. Run: .venv/bin/python enclosure/backpack_v2.py
Same frame as backpack.py: x across (0 = centre, +x = link-port side), y = mm down from the console's top edge,
z = out from the console with z = 0 at the pack's velcro face (console flat back is at z = -VELCRO).
The console surface comes from the laser-scan height map (gbc-back-heightmap.npy), not from boxes.

Layout (see README "Backpack v2"):
  bar    battery lies along x at y = Y_AX, directly over the velcro pad. Port end at +x, bare.
  shelf  ESP32 lies flat, pins down, crosswise, just below the bar, in a tray tilted TILT deg to follow the hump.
         Its USB end points to +x; the plug lies in an open bay at the +x end.
  spool  USB cable slack: 3 turns round the bar in a groove next to the bare end (passes under the bar in a channel).
  pod    splice + resistors sit in a hump on the sliding lid, in the valley between bar and shelf.
Both the body and the lid are (nearly) prisms along x, so they print standing on their -x end without supports.
"""
import os, sys, json
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backpack as v1                              # helpers only (its __main__ block does not run)
from backpack import prism_x, box3, cyl, union, cut, overlap, pieces, _fix
from fitcheck_raster import raster

OUT = os.path.join(HERE, 'stl')

# ---- parts (README "Measured parts" + fit tests) ---------------------------------------------------
BATTERY_D, BATTERY_L = 24.5, 77.9
BORE_D, BORE_EASE = 24.8, 0.5                      # tested grip bore; eased between the two grip bands
PORT_FROM_END = 4.4
POCKET_L, POCKET_W, POCKET_H = 49.0, 26.5, 13.2
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8
USB_W = 1.2 + BOARD_H - 1.6                        # USB-C centre above the shelf underside: connector top = top of the 12.8 mm board (+-0.5, not measured)
USB_NOTCH_W, USB_NOTCH_UP = 13.0, 6.0
PLUG_W, PLUG_T, PLUG_L = 13.0, 8.0, 30.0
CABLE_D, CABLE_R = 4.0, 15.0
BATTERY_G, BOARD_G, CABLE_G, PLA = 90.0, 10.0, 25.0, 1.24 * 0.6   # ASSUMED masses; PLA g/cm3 x fill factor

# ---- console ---------------------------------------------------------------------------------------
G, GX0, NX, NY = 0.5, -40.0, 160, 268
HMAP = np.load(os.path.join(HERE, 'gbc-back-heightmap.npy')).astype(float)
H_FLAT = json.load(open(os.path.join(HERE, 'gbc-back-heightmap.json')))['flat_back_level_mm']
XS, YS = GX0 + (np.arange(NX) + 0.5) * G, (np.arange(NY) + 0.5) * G
VELCRO, VELCRO_MIN = 3.0, 2.0
HALF_W = 77.9 / 2                                  # console half-width over the flat zone / hump
FLAT = (-32.5, 32.0, 26.5, 60.0)                   # x0, x1, y0, y1 of the flat zone
CART_Y = 26.5                                      # cartridge / Game Boy Camera keep-out: everything above this
FRONT_T = 7.6                                      # front shell below the seam (fitcheck: v1 overall 57.1 mm)
V1_TOTAL, V1_Y = 57.1, (27.5, 127.6)

# ---- bar -------------------------------------------------------------------------------------------
WALL, FIT = 1.2, 0.15
Y_AX, Z_AX = 44.3, 15.1                            # battery axis
R_BORE, R_OUT = BORE_D / 2, BORE_D / 2 + WALL
XB0 = -HALF_W                                      # -x end of the pack (bed face when printing)
STOP_T = 2.0
BAT_X0 = XB0 + STOP_T                              # battery pushed against the stop wall ...
BAT_X1 = BAT_X0 + BATTERY_L                        # ... so its port end stands 2 mm past the +x edge
PORT_X = BAT_X1 - PORT_FROM_END
SPOOL_X0, SPOOL_X1, XB1 = 13.6, 28.6, 29.0         # cable groove; XB1 = end of the bar housing
R_GROOVE, R_FLANGE = R_BORE + 0.6, 16.0
R_CABLE = R_GROOVE + 0.05 + CABLE_D                # outside of the wound cable
GRIP = 10.0
FINGER_R = 8.0
PAD_Y0, PAD_Y1 = 27.3, 60.0                        # velcro face along y (x: XB0 .. SPOOL_X0)

# ---- shelf (local frame: u along the tilted shelf away from the bar, w out of its underside) ---------
TILT = 7.0
Y0S = 61.3                                         # hinge line: u = 0, w = 0  ->  (y, z) = (Y0S, 0)
FLOOR, W_RIM = 1.2, 1.2 + POCKET_H                 # tray rim at w = 14.4
LID_T = 1.6
W_TOP = W_RIM + LID_T
U_LAND, U_END = 32.6, 39.6                         # lid lands to U_LAND; rounded nose to U_END
PK_X0 = XB0 + 1.6
PK_X1 = PK_X0 + POCKET_L                           # USB end of the pocket
BAY_X0 = PK_X1 + 1.6                               # open plug bay from here to the +x edge
UC = POCKET_W / 2                                  # board / plug centreline in u
HOOD_X0, HOOD_X1, HOOD_RAMP = BAY_X0 - 0.2, 29.9, 12.5   # hood on the lid over the ESP32 plug; holds the splice
HOOD_TOP = W_TOP + 13.2
END_R = 1.5                                        # easing of the end faces
BPLUG_ANGLE = 24.0                                 # side-wall port: battery turned so the plug rises this much above +y
_c, _s = np.cos(np.radians(TILT)), np.sin(np.radians(TILT))

def to_world(p):
    """Shelf-local (u, w) polygon -> (y, z)."""
    return affinity.affine_transform(p, [_c, -_s, _s, _c, Y0S, 0.0])

def to_local(p):
    return affinity.affine_transform(p, [_c, _s, -_s, _c, -Y0S * _c, Y0S * _s])

def frustum(x0, x1, r0, r1, n=96):
    """Solid of revolution about the battery axis between x0 and x1."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = lambda x, r: np.c_[np.full(n, x), Y_AX + r * np.cos(a), Z_AX + r * np.sin(a)]
    v = np.vstack([ring(x0, r0), ring(x1, r1), [[x0, Y_AX, Z_AX], [x1, Y_AX, Z_AX]]])
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    m = trimesh.Trimesh(v, f)
    return _fix(m)

def arc(cu, cw, a, b, t0, t1, n=24):
    t = np.radians(np.linspace(t0, t1, n))
    return [(cu + a * np.cos(x), cw + b * np.sin(x)) for x in t]

def big(p):
    return max(p.geoms, key=lambda g: g.area) if hasattr(p, 'geoms') else p

# ---- 2D profiles -----------------------------------------------------------------------------------
BAR_C = Point(Y_AX, Z_AX)
TOE = Polygon([(PAD_Y0, 0), (PAD_Y0, 1.0), (Y_AX - R_OUT, 6.0), (Y_AX - R_OUT, 0)])
BAR_P = unary_union([BAR_C.buffer(R_OUT, 96), box(Y_AX - R_OUT, 0, Y_AX + R_OUT, Z_AX), TOE,
                     box(Y_AX, 0, Y0S + 0.5, 1.0)])                       # (y, z)
LIP_L = Polygon([(-3.6, W_RIM - 6), (0, W_RIM - 6), (0, W_TOP), (-1.2, W_TOP), (-3.6, W_TOP + 2.5)])   # bar-side lip block
NOSE_L = Polygon([(U_LAND - 6, 0), (U_LAND - 6, W_RIM), (U_LAND, W_RIM), (U_LAND, W_TOP)] +
                 arc(U_LAND + 1.0, 2.0, U_END - U_LAND - 1.0, W_TOP - 2.0, 90, 0)[1:] +
                 arc(U_END - 2.0, 2.0, 2.0, 2.0, 0, -90, 8)[1:])
TRAY_L = unary_union([box(-3.6, 0, U_LAND - 5, W_RIM), LIP_L, NOSE_L])    # shelf outer, local
SEAT_L = unary_union([box(-1.2, W_RIM, U_LAND + FIT, W_RIM + 0.8),         # lid seat: tongue slots both sides
                      box(0, W_RIM, U_LAND - 1.2, W_TOP + 5)])
POCKET_L2 = box(0, FLOOR, POCKET_W, W_RIM + 0.01)
BAR_LOC = to_local(BAR_C).buffer(R_OUT + 0.3, 96)
LID_PLATE = unary_union([box(-1.2 + FIT, W_RIM, U_LAND - FIT, W_RIM + 0.8 - FIT),
                         box(FIT, W_RIM, U_LAND - 1.2 - FIT, W_TOP)])
CAB_LOC = to_local(BAR_C).buffer(R_CABLE + 0.7, 96)                       # wound cable, seen from the shelf
HOOD_L = big(unary_union([Polygon([(FIT, W_RIM), (FIT, HOOD_TOP), (26, HOOD_TOP)] + arc(26, W_TOP + 0.2, U_LAND + 0.8 - 26, HOOD_TOP - W_TOP - 0.2, 90, 0)[1:] +
                                  [(U_LAND - 1.2 - FIT, W_TOP + 0.2), (U_LAND - 1.2 - FIT, W_RIM)]), LID_PLATE]).difference(CAB_LOC))
HOOD_CAV = big(unary_union([HOOD_L.buffer(-1.0).intersection(box(-9, W_TOP + 0.3, 99, 99)), box(max(1.4, 0), W_RIM - 0.01, U_LAND - 2.6, W_TOP + 2.0)]).difference(CAB_LOC.buffer(1.0)))
RAMP_L = big(HOOD_L.difference(to_local(BAR_C).buffer(R_FLANGE + 0.4, 96)).difference(LIP_L.buffer(0.25)))
OUTER_P = unary_union([BAR_P, to_world(TRAY_L)])                           # body outer (y, z)

def eased(profile, x0, x1, END_R=END_R):
    """Prism of `profile` along x with eased end edges: 45 deg chamfer at x0 (the bed face), quarter round at x1."""
    n = 6
    parts = [prism_x(profile, x0 + END_R - 0.01, x1 - END_R + 0.01)]
    for k in range(n):
        d0 = END_R * (n - k) / n                                           # chamfer
        t = (k + 1) / n
        d1 = END_R * (1 - np.sqrt(1 - t * t))                              # round
        a, b = x0 + END_R * k / n, x0 + END_R * (k + 1) / n
        parts.append(prism_x(big(profile.buffer(-d0)), a - 0.005, b + 0.005))
        a, b = x1 - END_R + END_R * k / n, x1 - END_R + END_R * (k + 1) / n
        parts.append(prism_x(big(profile.buffer(-d1)), a - 0.005, b + 0.005))
    return union(parts)

# ---- body ------------------------------------------------------------------------------------------
def spool_core():
    return union([frustum(XB0, SPOOL_X0, R_OUT, R_OUT),
                  frustum(SPOOL_X0 - 3.4, SPOOL_X0 - 1.0, R_OUT, R_FLANGE), frustum(SPOOL_X0 - 1.0, SPOOL_X0, R_FLANGE, R_FLANGE),
                  frustum(SPOOL_X0 - 0.01, XB1, R_GROOVE, R_GROOVE),
                  frustum(SPOOL_X1 - (R_FLANGE - R_GROOVE), SPOOL_X1, R_GROOVE, R_FLANGE), frustum(SPOOL_X1, XB1, R_FLANGE, R_FLANGE),
                  frustum(XB1 - 0.01, BAT_X1, R_OUT, R_OUT)])                  # collar round the port end (window cut below)

def port_window():
    """Slot in the collar, open at the +x end: the plug sits in it, which keeps the port lined up."""
    return rot_x(box3(PORT_X - 7.0, Y_AX, Z_AX - 7.0, BAT_X1 + 2, Y_AX + 30, Z_AX + 7.0), BPLUG_ANGLE)

def build_body():
    core = spool_core()
    shell = union([eased(OUTER_P, XB0, HALF_W), core])
    # cable channel: everything within reach of the wound cable, from the groove to the +x end, except the tube itself
    chan = cut(union([frustum(SPOOL_X0, HALF_W + 1, R_CABLE + 0.6, R_CABLE + 0.6),
                      box3(SPOOL_X0, 20, -1, HALF_W + 1, Y_AX + 6, Z_AX),
                      box3(XB1, 20, -1, HALF_W + 1, Y_AX + R_CABLE, 60)]), [core])
    cuts = [chan,
            frustum(BAT_X0, BAT_X1 + 1, R_BORE, R_BORE),                                     # grip bore
            port_window(),
            frustum(BAT_X0 + GRIP, XB1 - GRIP, R_BORE + BORE_EASE / 2, R_BORE + BORE_EASE / 2),
            frustum(XB0 - 1, BAT_X0 + 1, FINGER_R, FINGER_R),                                # push-out hole
            prism_x(to_world(POCKET_L2), PK_X0, PK_X1),                                      # board pocket
            prism_x(to_world(box(0, FLOOR, POCKET_W, 60)), BAY_X0, HALF_W + 1),              # plug bay (open top and end)
            prism_x(to_world(box(UC - USB_NOTCH_W / 2, FLOOR + USB_NOTCH_UP, UC + USB_NOTCH_W / 2, 60)), PK_X1 - 1, BAY_X0 + 1),
            lbox(PK_X1 - 1, BAY_X0 + 1, 21.0, 25.5, W_RIM - 3.5, 60),                        # wire notch: splice -> board
            lbox(33.0, 36.0, 0.5, 1.9, -2, FLOOR + 1), lbox(33.0, 36.0, 5.6, 7.0, -2, FLOOR + 1),  # zip-tie slots for the link cable
            prism_x(to_world(SEAT_L), PK_X0, HALF_W + 1)]                                    # lid slides in from +x
    body = cut(shell, cuts)
    # two shallow dimples under the shelf for 1.5-2 mm felt dots (stop it rocking onto the hump)
    dots = [cyl('z', 5.0, -5, 0, x, 0) for x in (-24.0, 2.0)]
    for d in dots:
        d.apply_transform(trimesh.transformations.rotation_matrix(np.radians(TILT), (1, 0, 0)))
        d.apply_translation((0, Y0S + 27.0 * _c + 0.5 * _s, 27.0 * _s - 0.5 * _c + 0.4))
    return cut(body, dots)

def build_lid():
    x0 = PK_X0 + FIT
    plate = eased(to_world(LID_PLATE), x0, HOOD_X0 + 0.01, 0.4)
    n = 25
    ramp = [prism_x(to_world(big(RAMP_L.intersection(box(-99, 0, 99, W_TOP + (HOOD_TOP - W_TOP) * (k + 1) / n)))),
                    HOOD_X0 - HOOD_RAMP * (n - k) / n, HOOD_X0 - HOOD_RAMP * (n - k - 1) / n + 0.01) for k in range(n)]
    hood = cut(prism_x(to_world(HOOD_L), HOOD_X0, HOOD_X1), [prism_x(to_world(HOOD_CAV), HOOD_X0 + 1.0, HOOD_X1 + 1)])
    arch = lbox(HOOD_X0 - 0.3, HOOD_X0 + 1.5, UC - 7.0, UC + 7.0, W_RIM - 0.01, USB_W + PLUG_T / 2 + 0.5)   # plug nose passes the hood's end wall
    return cut(union([plate, hood] + ramp), [arch])

def build_feel():
    """Outer shape only: body + lid fused, no pocket details, with a 3 mm block standing in for the velcro."""
    shell = union([eased(big(OUTER_P.union(to_world(LID_PLATE)).buffer(0.3).buffer(-0.3)), XB0, HALF_W), spool_core(), build_lid()])
    hollow = [frustum(XB0 + 1.2, BAT_X1 + 1, R_BORE - 0.4, R_BORE - 0.4),
              prism_x(to_world(box(0.4, FLOOR, POCKET_W, W_RIM - 0.4)), PK_X0, HALF_W + 1)]
    shell = cut(shell, hollow)
    pad = Polygon([(PAD_Y0, 0.01), (PAD_Y1, 0.01), (PAD_Y1, -VELCRO), (PAD_Y0, -VELCRO)])
    spacer = union([prism_x(pad, FLAT[0] + VELCRO, SPOOL_X0 - 0.5)] +
                   [prism_x(Polygon([(PAD_Y0, 0.01), (PAD_Y1, 0.01), (PAD_Y1, -VELCRO * (k + 1) / 6), (PAD_Y0, -VELCRO * (k + 1) / 6)]),
                            FLAT[0] + VELCRO * k / 6, FLAT[0] + VELCRO * (k + 1) / 6 + 0.01) for k in range(6)])
    return union([shell, spacer])

# ---- stand-ins -------------------------------------------------------------------------------------
def lbox(x0, x1, u0, u1, w0, w1):
    return prism_x(to_world(box(u0, w0, u1, w1)), x0, x1)

def rot_x(m, deg):
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), (1, 0, 0), (0, Y_AX, Z_AX)))
    return m

def console_solid(velcro):
    """Watertight solid under the scanned back surface, in pack z (flat back at z = -velcro)."""
    z = np.where(np.isfinite(HMAP), HMAP, -8.0) - H_FLAT - velcro
    gx, gy = np.meshgrid(XS, YS)
    top = np.c_[gx.ravel(), gy.ravel(), z.ravel()]
    bot = top.copy(); bot[:, 2] = -45.0
    idx = np.arange(NX * NY).reshape(NY, NX)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    f = [np.c_[a, b, c], np.c_[a, c, d], np.c_[a, c, b] + NX * NY, np.c_[a, d, c] + NX * NY]
    n = NX * NY
    for e in (idx[0, :], idx[:, -1], idx[-1, ::-1], idx[::-1, 0]):
        p, q = e[:-1], e[1:]
        f += [np.c_[p, q + n, q], np.c_[p, p + n, q + n]]
    m = trimesh.Trimesh(np.vstack([top, bot]), np.vstack(f), process=False)
    assert m.is_volume, 'console solid'
    return m

def tube(points, r=CABLE_D / 2):
    """Render-only cable: a chain of short cylinders through `points`."""
    return trimesh.util.concatenate([trimesh.creation.cylinder(radius=r, segment=[p, q], sections=10)
                                     for p, q in zip(points[:-1], points[1:])])

def standins():
    s = {}
    s['battery'] = frustum(BAT_X0, BAT_X1, BATTERY_D / 2, BATTERY_D / 2)
    bx0 = PK_X0 + (POCKET_L - BOARD_L) / 2
    s['board'] = union([lbox(bx0, bx0 + BOARD_L, 0.3, 0.3 + BOARD_W, FLOOR, FLOOR + BOARD_H),
                        lbox(bx0 + BOARD_L - 1, bx0 + 50.0, UC - 4.5, UC + 4.5, USB_W - 1.6, USB_W + 1.6)])
    px = bx0 + 50.0 + 0.1
    s['esp_plug'] = union([lbox(px, px + PLUG_L, UC - PLUG_W / 2, UC + PLUG_W / 2, USB_W - PLUG_T / 2, USB_W + PLUG_T / 2),
                           lbox(px + PLUG_L - 1, px + PLUG_L + 10, UC - 2, UC + 2, USB_W - 2, USB_W + 2)])
    r0 = BATTERY_D / 2 + 0.2                                               # side-wall port: 13 x 13 covers either plug orientation
    s['battery_plug_side'] = rot_x(union([box3(PORT_X - 6.5, Y_AX + r0, Z_AX - 6.5, PORT_X + 6.5, Y_AX + r0 + PLUG_L, Z_AX + 6.5),
                                          box3(PORT_X - 2, Y_AX + r0 + PLUG_L - 1, Z_AX - 2, PORT_X + 2, Y_AX + r0 + PLUG_L + 10, Z_AX + 2)]),
                                   BPLUG_ANGLE)
    s['battery_plug_end'] = union([box3(BAT_X1, Y_AX - 6.5, Z_AX - 6.5, BAT_X1 + PLUG_L, Y_AX + 6.5, Z_AX + 6.5),
                                   box3(BAT_X1 + PLUG_L - 1, Y_AX - 2, Z_AX - 2, BAT_X1 + PLUG_L + 10, Y_AX + 2, Z_AX + 2)])
    s['splice'] = lbox(HOOD_X0 + 1.1, HOOD_X0 + 16.1, 3.9, 28.9, USB_W + PLUG_T / 2 + 0.1, USB_W + PLUG_T / 2 + 10.1)   # 15 x 25 x 10, above the plug
    zl = -H_FLAT - VELCRO                                                  # seam plane in pack z
    s['link_plug'] = box3(HALF_W - 0.5, 27.0, zl - 6.0, HALF_W + 32.0, 39.5, zl + 8.0)     # ASSUMED 12.5 x 14 x 32 at the port
    s['cart_keepout'] = box3(-70, -60, -45, 70, CART_Y, 90)
    s['cable_spool'] = cut(frustum(SPOOL_X0 + 0.1, SPOOL_X0 + 0.1 + 3 * CABLE_D, R_CABLE, R_CABLE),
                           [frustum(SPOOL_X0 - 1, SPOOL_X1, R_GROOVE + 0.05, R_GROOVE + 0.05)])
    s['console'] = console_solid(VELCRO)
    s['console_2mm'] = console_solid(VELCRO_MIN)
    return s

# ---- print orientation: stand on the -x end ---------------------------------------------------------
def to_bed(m):
    # The design frame (x right, y DOWN, z towards you when you look at the back) is LEFT-handed, so the export
    # mirrors once (swap x and z = a reflection) and flips the facets; the printed part is then the right way round.
    p = trimesh.Trimesh(m.vertices[:, [2, 1, 0]], m.faces[:, ::-1], process=False)
    p.apply_translation(-p.bounds[0])
    assert p.volume > 0
    return p

def save(name, m):
    assert m.is_watertight, name
    assert pieces(m) == 1, name + ' is not one solid'
    m.export(os.path.join(OUT, name))
    print(f'{name}: {m.extents.round(1)} mm, watertight, one solid, {m.volume / 1000:.1f} cm3 (~{m.volume / 1000 * PLA:.0f} g at 60% fill)')

def grids(meshes):
    tri = np.vstack([m.triangles for m in meshes])
    lo = raster(tri, 0, 1, 2, GX0, 0.0, G / 2, NX * 2, NY * 2, 'min').reshape(NY, 2, NX, 2)
    hi = raster(tri, 0, 1, 2, GX0, 0.0, G / 2, NX * 2, NY * 2, 'max').reshape(NY, 2, NX, 2)
    with np.errstate(all='ignore'):
        return np.nanmin(lo, axis=(1, 3)), np.nanmax(hi, axis=(1, 3))

def ci(x): return int(np.floor((x - GX0) / G))
def rj(y): return int(np.floor(y / G))

if __name__ == '__main__':
    np.seterr(all='ignore')
    os.makedirs(OUT, exist_ok=True)
    body, lid, feel = build_body(), build_lid(), build_feel()
    save('backpack2-body.stl', to_bed(body))
    save('backpack2-lid.stl', to_bed(lid))
    save('backpack2-feel-test.stl', to_bed(feel))
    s = standins()
    both = union([body, lid])
    b = both.bounds
    print(f'assembled: x {b[0][0]:.1f}..{b[1][0]:.1f}, y {b[0][1]:.1f}..{b[1][1]:.1f}, z {b[0][2]:.1f}..{b[1][2]:.1f} -> {both.extents.round(1)} mm')

    print('checks (overlap volumes, mm3):')
    def clear(an, a, bn, b_, tol=0.5):
        v = overlap(a, b_)
        print(f'  {an} vs {bn}: {v:.2f}')
        assert v < tol, (an, bn, v)
    for pn, p in (('body', body), ('lid', lid)):
        for k in ('battery', 'board', 'esp_plug', 'battery_plug_side', 'splice', 'link_plug',
                  'cable_spool', 'console', 'console_2mm', 'cart_keepout'):
            clear(pn, p, k, s[k])
    clear('body', body, 'lid', lid)
    for a_, b_ in (('esp_plug', 'battery_plug_side'), ('esp_plug', 'battery'), ('cable_spool', 'esp_plug'), ('cable_spool', 'battery_plug_side'),
                   ('cable_spool', 'cart_keepout'), ('cable_spool', 'console'), ('battery_plug_side', 'console'), ('esp_plug', 'console_2mm'),
                   ('battery_plug_side', 'cart_keepout'), ('splice', 'board'), ('splice', 'esp_plug'), ('splice', 'cable_spool'), ('splice', 'battery_plug_side'), ('esp_plug', 'link_plug')):
        clear(a_, s[a_], b_, s[b_])
    v2 = overlap(s['cable_spool'], s['console_2mm'])
    print(f'  cable_spool vs console on 2 mm velcro: {v2:.1f} mm3 (cable {CABLE_D} mm; the channel is {Z_AX - R_GROOVE + VELCRO_MIN:.2f} high then)')
    fat = frustum(BAT_X0, XB1, R_BORE + 0.2, R_BORE + 0.2)
    assert overlap(body, fat) > 50, 'bore too loose'
    assert b[0][1] >= CART_Y and b[0][0] >= -HALF_W - 0.01 and b[1][0] <= BAT_X1 + 0.01   # only the battery collar passes the +x edge

    # ---- fit on the scanned surface -----------------------------------------------------------------
    U, T = grids([body, lid])
    zc = HMAP - H_FLAT - VELCRO
    gap = U - zc
    foot = np.isfinite(U)
    padface = foot & (U < 0.02)
    inflat = (XS[None, :] > FLAT[0]) & (XS[None, :] < FLAT[1]) & (YS[:, None] > FLAT[2]) & (YS[:, None] < FLAT[3])
    good = padface & (np.abs(gap - VELCRO) <= 0.5)
    jm, im = np.unravel_index(np.nanargmin(np.where(foot & ~padface, gap, np.nan)), gap.shape)
    print(f'footprint {foot.sum() * G * G:.0f} mm2, y {YS[np.where(foot)[0].min()] - G / 2:.1f}..{YS[np.where(foot)[0].max()] + G / 2:.1f}')
    print(f'velcro face (underside at z = 0): {padface.sum() * G * G:.0f} mm2; inside the flat zone {(padface & inflat).sum() * G * G:.0f} mm2; '
          f'facing surface within {VELCRO} +-0.5 mm: {good.sum() * G * G:.0f} mm2 (x {XS[np.where(good)[1].min()] - G / 2:.1f}..{XS[np.where(good)[1].max()] + G / 2:.1f}, '
          f'y {YS[np.where(good)[0].min()] - G / 2:.1f}..{YS[np.where(good)[0].max()] + G / 2:.1f})')
    print(f'smallest gap away from the pad: {gap[jm, im]:.2f} mm at x {XS[im]:.1f}, y {YS[jm]:.1f} (on {VELCRO} mm velcro; {gap[jm, im] - 1:.2f} on {VELCRO_MIN} mm)')
    assert np.nanmin(gap) >= 1.2, "less than 0.2 mm left on squashed velcro"
    shelf = foot & (YS[:, None] > Y0S + 1)
    print(f'gap under the shelf (y > {Y0S + 1:.1f}): min {np.nanmin(gap[shelf]):.2f}, median {np.nanmedian(gap[shelf]):.2f}, max over |x|<30 {np.nanmax(gap[shelf & (np.abs(XS)[None, :] < 30)]):.2f}')
    door = foot & (np.abs(XS)[None, :] < 30) & (YS[:, None] > 73) & (YS[:, None] < 113)
    print(f'AA door (x +-30, y 73..113, 2400 mm2): {door.sum() * G * G:.0f} mm2 covered, down to y {YS[np.where(door)[0].max()] + G / 2:.1f}')

    # ---- ergonomics ---------------------------------------------------------------------------------
    Uc, Tc = grids([body, lid, s['cable_spool'], s['esp_plug'], s['battery_plug_side']])
    ZOFF = H_FLAT + VELCRO
    def col(A, x):
        return np.nanmax(A[:, ci(x - 1.0):ci(x + 1.0) + 1], axis=1)
    cons = {x: col(HMAP, x) + FRONT_T for x in (0, -25, 25)}
    print('ergonomics: thickness of console + pack, mm (console alone in brackets; v1 was 57.1 from y 27.5 to 127.6)')
    print('    y:      ' + ''.join(f'{y:>12d}' for y in range(30, 131, 10)))
    prof = {}
    for x in (0, -25, 25):
        t = np.where(np.isfinite(col(T, x)), col(T, x) + ZOFF + FRONT_T, cons[x])
        tc = np.where(np.isfinite(col(Tc, x)), col(Tc, x) + ZOFF + FRONT_T, cons[x])
        prof[x] = (t, tc)
        print(f'  x = {x:+3d}: ' + ''.join(f'{t[rj(y)]:6.1f}({cons[x][rj(y)]:4.1f})' for y in range(30, 131, 10)))
        print(f'   +cable: ' + ''.join(f'{tc[rj(y)]:6.1f}      ' for y in range(30, 131, 10)))
    for x in (0, -25, 25):
        t, tc = prof[x]
        print(f'  x = {x:+3d}: max {np.nanmax(t):.1f} at y {YS[np.nanargmax(t)]:.0f}; with cable/plugs {np.nanmax(tc):.1f} at y {YS[np.nanargmax(tc)]:.0f}; '
              f'mean over y 27.5..127.6 {np.nanmean(t[rj(27.5):rj(127.6)]):.1f} (v1 {V1_TOTAL}); last covered y {YS[np.where(np.isfinite(col(T, x)))[0].max()] + G / 2:.1f}')
    # hand zones (x0, x1, y0, y1, name, max height of the pack above the local console surface)
    ZONES = [(-32.0, HOOD_X0 - HOOD_RAMP - 1.0, Y0S + 2, 78.0, 'index fingers: low shelf (measured inside the rolled-off shoulder)', 19.5),
             (-HALF_W, HALF_W, 101.5, 133.5, 'middle/ring/little fingers: nothing', 0.0),
             (-60.0, -HALF_W - 0.55, 26.5, 133.5, 'right hand side (power switch): nothing', 0.0),
             (HALF_W + 0.55, 60.0, 92.0, 133.5, 'left palm side: nothing', 0.0)]
    above = Tc + ZOFF - np.where(np.isfinite(HMAP), HMAP, 0.0)
    for x0, x1, y0, y1, name, lim in ZONES:
        sel = above[rj(y0):rj(y1), max(ci(x0), 0):min(ci(x1), NX - 1) + 1]
        mx = np.nanmax(sel) if np.isfinite(sel).any() else 0.0
        print(f'  zone "{name}" x {x0:.0f}..{x1:.0f}, y {y0:.0f}..{y1:.0f}: pack stands at most {mx:.1f} mm above the console there (limit {lim})')
        assert mx <= lim + 1e-6, name
    xmin = min(m.bounds[0][0] for m in (body, lid, s['cable_spool'], s['battery']))
    print(f'  sideways: nothing beyond the -x edge ({xmin + HALF_W:+.1f}); on +x the battery end and its collar stand {BAT_X1 - HALF_W:.1f} mm proud, a 30 mm ESP32 plug '
          f'{s["esp_plug"].bounds[1][0] - 10 - HALF_W:.1f} mm')
    print(f'  side-wall battery plug at {BPLUG_ANGLE:.0f} deg: tip {s["battery_plug_side"].bounds[1][2] + ZOFF + FRONT_T:.1f} mm overall at x {PORT_X - 6.5:.1f}..{PORT_X + 6.5:.1f}, '
          f'y up to {s["battery_plug_side"].bounds[1][1]:.1f}')
    # centre of mass
    items = [(body.center_mass, body.volume / 1000 * PLA, 'body'), (lid.center_mass, lid.volume / 1000 * PLA, 'lid'),
             (s['battery'].center_mass, BATTERY_G, 'battery'), (s['board'].center_mass, BOARD_G, 'board'),
             (s['cable_spool'].center_mass, CABLE_G, 'cable+plugs')]
    mass = sum(i[1] for i in items)
    com = sum(np.array(i[0]) * i[1] for i in items) / mass
    gj, gi = np.where(good)
    pc = (XS[gi].mean(), YS[gj].mean())
    print('  masses (ASSUMED battery/board/cable): ' + ', '.join(f'{n} {m:.0f} g' for _, m, n in items) + f' = {mass:.0f} g')
    print(f'  centre of mass x {com[0]:+.1f}, y {com[1]:.1f}, {com[2] + VELCRO:.1f} mm off the back; good velcro area x {XS[gi].min():.1f}..{XS[gi].max():.1f}, '
          f'y {YS[gj].min():.1f}..{YS[gj].max():.1f}, centroid ({pc[0]:+.1f}, {pc[1]:.1f}) -> offset ({com[0] - pc[0]:+.1f}, {com[1] - pc[1]:+.1f})')
    assert XS[gi].min() < com[0] < XS[gi].max() and YS[gj].min() < com[1] < YS[gj].max(), 'centre of mass is not over the pad'
    print(f'  battery axis y {Y_AX}, pad y {PAD_Y0}..{PAD_Y1}; shelf tilt {TILT} deg; bar top {Z_AX + R_OUT + ZOFF + FRONT_T:.1f}, wound cable {Z_AX + R_CABLE + ZOFF + FRONT_T:.1f} overall')
    print('print (standing on the -x end):')
    for nm, m in (('body', to_bed(body)), ('lid', to_bed(lid)), ('feel-test', to_bed(feel))):
        nrm, ar, cen = m.face_normals, m.area_faces, m.triangles_center
        bad = (nrm[:, 2] < -0.72) & (cen[:, 2] > 0.05)
        zs = np.round(cen[bad][:, 2])
        big_ = [(z, ar[bad][zs == z].sum()) for z in np.unique(zs) if ar[bad][zs == z].sum() >= 45 and z > 2]
        print(f'  {nm}: downward-facing area off the bed {ar[bad].sum():.0f} mm2 (mostly 0.25-0.5 mm stair steps of the eased ends and 45 deg ramps); '
              f'real bridges: ' + (', '.join(f'{a_:.0f} mm2 at height {z:.0f}' for z, a_ in big_) or 'none'))

    if os.environ.get('NOIMG'):
        sys.exit()
    import backpack_v2_images as im2
    im2.render(sys.modules['__main__'], body, lid, feel, s, dict(U=U, T=T, Tc=Tc, gap=gap, good=good, padface=padface, foot=foot,
                                                              prof=prof, cons=cons, com=com, zones=ZONES))
