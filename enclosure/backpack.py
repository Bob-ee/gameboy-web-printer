"""Backpack enclosure: Ryobi USB battery + NodeMCU ESP-32S, velcroed to the back of a Game Boy Color.
Run: .venv/bin/python enclosure/backpack.py
All sizes in mm. Measurements come from README.md and the fit-test prints.

Design frame (looking at the BACK of the console):
  x = across the console, 0 at its centre, +x = link-port / volume-wheel side, -x = power-switch side
  y = distance down from the console's top edge
  z = out from the console; z = 0 is the backpack's velcro face (console's flat back is at z = -VELCRO)
Layout: battery and ESP32 both lie lengthwise (along y), side by side. Battery column on -x, electronics
bay on +x. Both USB-C plugs are at the bottom end; the cable slack coils in the bay above the board.
"""
import os
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'stl')

# ---- measured parts -------------------------------------------------------------------------------
BATTERY_D, BATTERY_L = 24.5, 77.9
BORE_D = BATTERY_D + 0.3            # fit-test ring #1, "perfect"
PORT_FROM_TOP = 4.4                 # battery USB-C port centre from the battery's top end
POCKET_L, POCKET_W, POCKET_H = 49.0, 26.5, 13.2   # fit-test tray pocket, "fits like a glove"
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8
USB_NOTCH_W, USB_NOTCH_UP = 13.0, 6.0             # notch in the tray end wall, starts 6 mm above the floor
PLUG_W, PLUG_T, PLUG_L = 13.0, 8.0, 30.0          # straight USB-C plug body incl. strain relief (worst case)
CABLE_D, CABLE_R = 4.0, 15.0                      # USB cable thickness and minimum bend radius
LINK_CABLE_D = 4.0

# ---- console (README "Game Boy Color geometry") ---------------------------------------------------
GBC_W, GBC_L = 78.6, 133.5
FLAT_Y0, FLAT_Y1 = 28.0, 60.0       # flat part of the back
HUMP_Y0, HUMP_Y1, HUMP_H = 62.0, 110.0, 5.0       # battery compartment, proud of the flat back
VELCRO = 3.0                        # hook + loop pair, total
HUMP_MARGIN = 1.5

# ---- enclosure ------------------------------------------------------------------------------------
WALL, FLOOR, LID_T, FIT = 1.6, 1.2, 1.6, 0.2
Y0 = 27.5                           # top end of the backpack (just below the cartridge slot)
PAD_Y1 = 60.0                       # velcro pad runs Y0..PAD_Y1; the underside is relieved beyond it
Z_REL = HUMP_H - VELCRO + HUMP_MARGIN             # underside height over the hump (3.5)
Z_FLOOR = Z_REL + FLOOR                           # inside floor of the electronics bay
XL, XR = -GBC_W / 2, GBC_W / 2
AX_X = XL + WALL + BORE_D / 2                     # battery axis
AX_Z = Z_REL + WALL + BORE_D / 2
R_OUT = BORE_D / 2 + WALL
XDIV = AX_X + R_OUT                               # bay-side face of the battery column
TOP = AX_Z + R_OUT                                # overall height above the velcro face
WALL_TOP = TOP - LID_T
BAY_X0, BAY_X1 = XDIV, XR - WALL                  # electronics bay, inside
PKT_X1 = BAY_X1                                   # ESP32 pocket sits against the +x wall
PKT_X0 = PKT_X1 - POCKET_W
PKT_Y0 = Y0 + WALL
PKT_Y1 = PKT_Y0 + POCKET_L                        # USB end of the pocket (points down the console)
PKT_TOP = Z_FLOOR + POCKET_H
PKT_CX = (PKT_X0 + PKT_X1) / 2
USB_Z = Z_FLOOR + 8.5 + 1.6 + 1.6                 # USB-C connector centre: pins + PCB + half connector
ESP_PLUG_Y0 = PKT_Y1 + WALL
ESP_PLUG_Y1 = ESP_PLUG_Y0 + PLUG_L
BAT_PORT_Y = ESP_PLUG_Y1 + 1.9 + PLUG_T / 2       # battery plug passes just below the ESP32 plug's end
BAT_TOP_Y = BAT_PORT_Y + PORT_FROM_TOP            # battery's top (port) end, points down the console
BAT_STOP_Y = BAT_TOP_Y - BATTERY_L                # where the battery's bottom end rests
EXPOSED = 15.0
TUBE_Y1 = BAT_TOP_Y - EXPOSED                     # battery column ends here; the rest of the battery is bare
FINGER_D = 18.0                                   # push-out hole behind the battery
GRIP = 12.0                                       # bore is the tested diameter only for this length at each end
BORE_EASE = 0.5                                   # ...and this much larger in between
YEND = 127.6                                      # bottom end of the backpack
ENDWALL_T = 2.0                                   # end wall is part of the lid
CURB_Z = Z_FLOOR + 4.3                            # low kerb where the battery plug enters the bay
STUB_Y1 = TUBE_Y1 + 3.0
LEDGE_W, LEDGE_H = 1.2, 1.6
LINK_HOLE_D, LINK_HOLE_Y, LINK_HOLE_Z = 4.8, Y0 + 6.0, WALL_TOP - 6.0
BOSS = 6.0
SCREW_PILOT_D, SCREW_CLEAR_D = 2.6, 3.4           # M3 x 8 self-tapping (or machine) screws
BOSS1 = (BAY_X0 + BOSS / 2, PKT_Y0 + BOSS / 2)
BOSS2 = (BAY_X1 - BOSS / 2, YEND - ENDWALL_T - FIT - BOSS / 2)   # bottom corner, hangs off the +x wall
BATTERY_TILT = 6.0                                # deg; battery turned so its plug rises over the ESP32 cable

# ---- helpers --------------------------------------------------------------------------------------
def extrude(shape, h, z=0.0):
    m = trimesh.creation.extrude_polygon(shape, h)
    m.apply_translation((0, 0, z))
    return m

def _fix(m):
    if m.volume < 0:
        m.invert()
    return m

def prism_y(shape_xz, y0, y1):
    """Extrude an (x, z) profile along y."""
    m = trimesh.creation.extrude_polygon(shape_xz, y1 - y0)
    m.apply_transform([[1, 0, 0, 0], [0, 0, 1, y0], [0, 1, 0, 0], [0, 0, 0, 1]])
    return _fix(m)

def prism_x(shape_yz, x0, x1):
    """Extrude a (y, z) profile along x."""
    m = trimesh.creation.extrude_polygon(shape_yz, x1 - x0)
    m.apply_transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]])
    return _fix(m)

def box3(x0, y0, z0, x1, y1, z1):
    return trimesh.creation.box(bounds=[[x0, y0, z0], [x1, y1, z1]])

def cyl(axis, r, a0, a1, c1, c2, sections=96):
    """Cylinder along 'x', 'y' or 'z' from a0 to a1; c1, c2 are the other two coordinates in xyz order."""
    m = trimesh.creation.cylinder(radius=r, height=a1 - a0, sections=sections)
    mid = (a0 + a1) / 2
    if axis == 'z':
        m.apply_translation((c1, c2, mid))
    elif axis == 'y':
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        m.apply_translation((c1, mid, c2))
    else:
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))
        m.apply_translation((mid, c1, c2))
    return m

def union(parts):
    return parts[0] if len(parts) == 1 else trimesh.boolean.union(parts, engine='manifold')

def cut(a, parts):
    return trimesh.boolean.difference([a, union(parts)], engine='manifold')

def overlap(a, b):
    m = trimesh.boolean.intersection([a, b], engine='manifold')
    return 0.0 if m.is_empty else abs(m.volume)

def round_bottom(shape, z0, r_left, r_right):
    mask = unary_union([box(XL + r_left, z0, XR - r_right, 99), box(XL, z0 + r_left, 0, 99),
                        box(0, z0 + r_right, XR, 99),
                        Point(XL + r_left, z0 + r_left).buffer(r_left, 32),
                        Point(XR - r_right, z0 + r_right).buffer(r_right, 32)])
    return shape.intersection(mask)

def outline(z0, r_left, r_right=2.0):
    """Outer (x, z) cross-section: battery column with a rounded outer shoulder + electronics bay."""
    col = unary_union([box(XL, z0, XDIV, AX_Z), Point(AX_X, AX_Z).buffer(R_OUT, 64), box(AX_X, AX_Z, XDIV, TOP)])
    return round_bottom(unary_union([col, box(XDIV - 0.01, z0, XR, WALL_TOP)]), z0, r_left, r_right)

# ---- body -----------------------------------------------------------------------------------------
def build_body():
    bay_tail = round_bottom(box(XDIV - 0.01, Z_REL, XR, WALL_TOP), Z_REL, 0.01, 2.0)
    solids = [
        prism_y(outline(0.0, 3.0), Y0, PAD_Y1),                       # velcro pad section
        prism_y(outline(Z_REL, 8.0), PAD_Y1 - 0.01, TUBE_Y1),         # relieved section over the hump
        prism_y(bay_tail, TUBE_Y1 - 0.01, YEND),                      # bay continues past the battery column
        box3(XDIV - WALL, TUBE_Y1 - 0.01, Z_REL, XDIV + 0.01, STUB_Y1, WALL_TOP),   # divider stub
        box3(XDIV - WALL, TUBE_Y1 - 0.01, Z_REL, XDIV + 0.01, YEND, CURB_Z),        # kerb under the battery plug
    ]
    body = union(solids)

    cone = trimesh.creation.cone(radius=BORE_D / 2, height=BORE_D / 2, sections=96)   # 45 deg battery stop
    cone.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    cone.apply_translation((AX_X, BAT_STOP_Y, AX_Z))
    cuts = [
        cyl('y', BORE_D / 2, BAT_STOP_Y - 0.01, TUBE_Y1 + 1, AX_X, AX_Z),
        cyl('y', (BORE_D + BORE_EASE) / 2, BAT_STOP_Y + GRIP, TUBE_Y1 - GRIP, AX_X, AX_Z),
        cone,
        cyl('y', FINGER_D / 2, Y0 - 1, BAT_STOP_Y - 1, AX_X, AX_Z),
        box3(BAY_X0, PKT_Y0, Z_FLOOR, BAY_X1, YEND + 1, TOP + 1),                    # electronics bay
        box3(BAY_X0 - WALL - 1, STUB_Y1, CURB_Z, BAY_X0 + 1, YEND + 1, TOP + 1),     # battery plug window
        cyl('x', LINK_HOLE_D / 2, BAY_X1 - 1, XR + 1, LINK_HOLE_Y, LINK_HOLE_Z, 48),  # link cable hole
    ]
    body = cut(body, cuts)

    # things standing in the bay
    cx = PKT_CX
    wire_notch = Polygon([(PKT_Y0 + 11, PKT_TOP - 3), (PKT_Y0 + 26, PKT_TOP - 3),
                          (PKT_Y0 + 29.2, PKT_TOP + 0.2), (PKT_Y0 + 11, PKT_TOP + 0.2)])
    tray_side = cut(box3(PKT_X0 - WALL, PKT_Y0 - 0.01, Z_FLOOR - 0.01, PKT_X0, PKT_Y1 + WALL, PKT_TOP),
                    [prism_x(wire_notch, PKT_X0 - WALL - 1, PKT_X0 + 1)])
    tray_end = cut(box3(PKT_X0 - WALL, PKT_Y1, Z_FLOOR - 0.01, PKT_X1 + 0.01, PKT_Y1 + WALL, PKT_TOP),
                   [box3(cx - USB_NOTCH_W / 2, PKT_Y1 - 1, Z_FLOOR + USB_NOTCH_UP, cx + USB_NOTCH_W / 2,
                         PKT_Y1 + WALL + 1, PKT_TOP + 1)])
    boss1 = cut(box3(BAY_X0 - 0.01, PKT_Y0 - 0.01, Z_FLOOR - 0.01, BAY_X0 + BOSS, PKT_Y0 + BOSS, WALL_TOP),
                [cyl('z', SCREW_PILOT_D / 2, WALL_TOP - 10, TOP, BOSS1[0], BOSS1[1], 32)])
    b2 = Polygon([(BAY_X1 + 0.01, BOSS2[1] - BOSS * 1.5), (BAY_X1 + 0.01, BOSS2[1] + BOSS / 2),
                  (BAY_X1 - BOSS, BOSS2[1] + BOSS / 2), (BAY_X1 - BOSS, BOSS2[1] - BOSS / 2)])   # 45 deg corbel underneath
    boss2 = cut(extrude(b2, 11.0, WALL_TOP - 11.0),
                [cyl('z', SCREW_PILOT_D / 2, WALL_TOP - 9.5, TOP, BOSS2[0], BOSS2[1], 32)])
    tie_rib = cut(box3(BAY_X0 + 11, PKT_Y0 - 0.01, Z_FLOOR - 0.01, BAY_X0 + 14, PKT_Y0 + 9, Z_FLOOR + 11),
                  [box3(BAY_X0 + 10, PKT_Y0 + 3, Z_FLOOR + 4, BAY_X0 + 15, PKT_Y0 + 6.5, Z_FLOOR + 6.5)])
    ledge = box3(BAY_X0 - 0.01, PKT_Y0 - 0.01, WALL_TOP - LEDGE_H, BAY_X0 + LEDGE_W, TUBE_Y1, WALL_TOP)
    return union([body, tray_side, tray_end, boss1, boss2, tie_rib, ledge])

# ---- lid ------------------------------------------------------------------------------------------
def build_lid():
    def plate(x0):
        return Polygon([(x0, WALL_TOP), (XR, WALL_TOP), (XR, TOP - 1.0), (XR - 1.0, TOP), (x0, TOP)])
    lip_z = WALL_TOP - 2.0
    parts = [
        prism_y(plate(BAY_X0 + FIT), Y0, TUBE_Y1 + FIT + 0.01),
        prism_y(plate(BAY_X0 - WALL), TUBE_Y1 + FIT, YEND),
        box3(BAY_X0 + FIT, YEND - ENDWALL_T, Z_FLOOR + FIT, BAY_X1 - FIT, YEND, WALL_TOP + 0.01),      # end wall
        box3(BAY_X0 + LEDGE_W + FIT, PKT_Y0 + BOSS + 3, lip_z, BAY_X0 + LEDGE_W + FIT + 1.2, TUBE_Y1 - 2, WALL_TOP + 0.01),
        box3(BAY_X1 - FIT - 1.2, PKT_Y0 + 12, lip_z, BAY_X1 - FIT, BOSS2[1] - BOSS * 1.5 - 2, WALL_TOP + 0.01),
    ]
    holes = [cyl('z', SCREW_CLEAR_D / 2, WALL_TOP - 1, TOP + 1, b[0], b[1], 32) for b in (BOSS1, BOSS2)]
    return cut(union(parts), holes)

# ---- stand-ins for checking -----------------------------------------------------------------------
def standins(plug_l=PLUG_L, tilt=BATTERY_TILT):
    s = {}
    s['battery'] = cyl('y', BATTERY_D / 2, BAT_STOP_Y, BAT_TOP_Y, AX_X, AX_Z)
    bx0 = PKT_X0 + (POCKET_W - BOARD_W) / 2
    by0 = PKT_Y0 + (POCKET_L - BOARD_L) / 2
    s['board'] = union([box3(bx0, by0, Z_FLOOR, bx0 + BOARD_W, by0 + BOARD_L, Z_FLOOR + BOARD_H),
                        box3(PKT_CX - 4.5, by0 + BOARD_L - 1, USB_Z - 1.6, PKT_CX + 4.5, by0 + 50.0, USB_Z + 1.6)])
    s['esp_plug'] = union([box3(PKT_CX - PLUG_W / 2, ESP_PLUG_Y0, USB_Z - PLUG_T / 2,
                                PKT_CX + PLUG_W / 2, ESP_PLUG_Y0 + plug_l, USB_Z + PLUG_T / 2),
                           cyl('y', CABLE_D / 2, ESP_PLUG_Y0 + plug_l - 1, YEND - ENDWALL_T - 0.05, PKT_CX, USB_Z, 24)])
    r0 = BATTERY_D / 2 + 0.2
    side = union([box3(AX_X + r0, BAT_PORT_Y - PLUG_T / 2, AX_Z - PLUG_W / 2,
                       AX_X + r0 + plug_l, BAT_PORT_Y + PLUG_T / 2, AX_Z + PLUG_W / 2),
                  cyl('x', CABLE_D / 2, AX_X + r0 + plug_l - 1, AX_X + r0 + plug_l + 12, BAT_PORT_Y, AX_Z, 24)])
    side.apply_transform(trimesh.transformations.rotation_matrix(-np.radians(tilt), (0, 1, 0), (AX_X, 0, AX_Z)))
    s['battery_plug_side'] = side
    s['battery_plug_end'] = box3(AX_X - PLUG_W / 2, BAT_TOP_Y, AX_Z - PLUG_T / 2,
                                 AX_X + PLUG_W / 2, BAT_TOP_Y + plug_l, AX_Z + PLUG_T / 2)
    s['wiring_bay'] = box3(BAY_X0 + 2, PKT_Y0 + 12, Z_FLOOR, BAY_X0 + 17, PKT_Y0 + 37, Z_FLOOR + 10)   # 15 x 25 x 10
    # console back: flat at z = -VELCRO, battery hump HUMP_H proud of it; bottom rounding ignored (falls away)
    s['console'] = union([box3(XL, 0, -20, XR, GBC_L, -VELCRO),
                          box3(XL, HUMP_Y0, -20, XR, HUMP_Y1, -VELCRO + HUMP_H)])
    # Game Boy Camera / cartridge keep-out: everything above the cartridge slot, any height
    s['cart_keepout'] = box3(XL - 20, -60, -20, XR + 20, 26.0, 80)
    # cable coil: two stacked laps round the bay above the board, centreline radius >= CABLE_R
    lap = box(BAY_X0 + LEDGE_W + 0.4, PKT_Y0 + 1.3, BAY_X1 - 1.3, YEND - ENDWALL_T - 1.3)
    ring = lap.buffer(-(CABLE_R + CABLE_D / 2), join_style=2).buffer(CABLE_R + CABLE_D / 2, 32).difference(
        lap.buffer(-(CABLE_R + CABLE_D / 2), join_style=2).buffer(CABLE_R - CABLE_D / 2, 32))
    s['cable_coil'] = extrude(ring, 2 * CABLE_D, PKT_TOP + 1.2)
    s['coil_lap_length'] = lap.buffer(-(CABLE_R + CABLE_D / 2), join_style=2).buffer(CABLE_R, 32).exterior.length
    return s

# ---- export orientation ---------------------------------------------------------------------------
def to_bed_body(m):
    """Stand the body on its top end (y = Y0 face on the bed)."""
    p = m.copy()
    p.apply_transform([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, -Y0], [0, 0, 0, 1]])
    p.apply_translation((0, -p.bounds[0][1], 0))
    return p

def to_bed_lid(m):
    """Lid lies outer face down."""
    p = m.copy()
    p.apply_transform([[-1, 0, 0, 0], [0, 1, 0, -Y0], [0, 0, -1, TOP], [0, 0, 0, 1]])
    return p

def overhang_report(name, m):
    """Area of faces pointing more than 45 deg downward that are not on the bed, binned by height."""
    n, a, c = m.face_normals, m.area_faces, m.triangles_center
    bad = (n[:, 2] < -0.72) & (c[:, 2] > 0.05)
    print(f'  {name}: downward-facing area off the bed = {a[bad].sum():.0f} mm2')
    if bad.any():
        zs = np.round(c[bad][:, 2])
        for z in np.unique(zs):
            sel = zs == z
            if a[bad][sel].sum() > 1.0:
                e = m.triangles[bad][sel].reshape(-1, 3)
                print(f'    at print height {z:.0f}: {a[bad][sel].sum():.0f} mm2, spans '
                      f'{np.ptp(e[:, 0]):.1f} x {np.ptp(e[:, 1]):.1f} mm')

def pieces(m):
    """Number of separate solids (union-find over shared vertices; no scipy/networkx needed)."""
    parent = np.arange(len(m.vertices))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in m.edges_unique:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    return len({find(i) for i in np.unique(m.faces)})

def save(name, m):
    assert m.is_watertight, name
    assert abs(m.bounds[0][2]) < 1e-6, name
    m.export(os.path.join(OUT, name))
    print(f'{name}: {m.extents.round(1)} mm, watertight, {m.volume / 1000:.1f} cm3')

# ---- previews -------------------------------------------------------------------------------------
def shade(items, forward, size=(900, 700), up=(0, 0, 1)):
    """Tiny z-buffer renderer. items = [(mesh, (r, g, b))]; forward = viewing direction."""
    f = np.array(forward, float); f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    light = np.array([-0.35, 0.45, 0.8]); light /= np.linalg.norm(light)
    tris, cols = [], []
    for m, col in items:
        t = m.triangles
        lam = np.abs(m.face_normals @ (-f)) * 0.55 + np.clip(m.face_normals @ light, 0, 1) * 0.35 + 0.15
        tris.append(t); cols.append(np.clip(lam[:, None] * np.array(col)[None, :], 0, 255))
    tris, cols = np.vstack(tris), np.vstack(cols)
    P = np.stack([tris @ r, tris @ u, tris @ f], axis=-1)
    lo, hi = P[..., :2].reshape(-1, 2).min(0), P[..., :2].reshape(-1, 2).max(0)
    sc = min((size[0] - 40) / (hi[0] - lo[0]), (size[1] - 40) / (hi[1] - lo[1]))
    X = (P[..., 0] - lo[0]) * sc + 20
    Y = size[1] - 20 - (P[..., 1] - lo[1]) * sc
    Z = P[..., 2]
    img = np.full((size[1], size[0], 3), 255, np.uint8)
    zb = np.full((size[1], size[0]), np.inf)
    for i in range(len(tris)):
        x, y, z = X[i], Y[i], Z[i]
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, size[0] - 1)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, size[1] - 1)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9 or x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        c = 1 - a - b
        zz = a * z[0] + b * z[1] + c * z[2]
        ok = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6) & (zz < zb[y0:y1 + 1, x0:x1 + 1])
        zb[y0:y1 + 1, x0:x1 + 1][ok] = zz[ok]
        img[y0:y1 + 1, x0:x1 + 1][ok] = cols[i]
    return Image.fromarray(img)

def section(items, axis, value, size=(900, 420), title=''):
    """Cross-section outlines. axis 0/1/2 = cut at x/y/z = value."""
    normal = np.eye(3)[axis]
    keep = [i for i in range(3) if i != axis]
    segs = []
    for m, col in items:
        s = trimesh.intersections.mesh_plane(m, normal, normal * value)
        if len(s):
            segs.append((s[:, :, keep], col))
    img = Image.new('RGB', size, 'white')
    d = ImageDraw.Draw(img)
    if not segs:
        return img
    allp = np.vstack([s.reshape(-1, 2) for s, _ in segs])
    lo, hi = allp.min(0), allp.max(0)
    sc = min((size[0] - 40) / (hi[0] - lo[0]), (size[1] - 60) / (hi[1] - lo[1]))
    for s, col in segs:
        for a, b in s:
            d.line([20 + (a[0] - lo[0]) * sc, size[1] - 20 - (a[1] - lo[1]) * sc,
                    20 + (b[0] - lo[0]) * sc, size[1] - 20 - (b[1] - lo[1]) * sc], fill=col, width=2)
    d.text((8, 6), f'{title}  ({"xyz"[keep[0]]} right, {"xyz"[keep[1]]} up; {sc:.1f} px/mm)', fill='black')
    return img

def stack(images, path):
    w, h = max(i.width for i in images), sum(i.height for i in images)
    sheet = Image.new('RGB', (w, h), 'white')
    y = 0
    for i in images:
        sheet.paste(i, (0, y)); y += i.height
    sheet.save(path)
    print('wrote', os.path.relpath(path, os.path.dirname(HERE)))

# ---- main -----------------------------------------------------------------------------------------
if __name__ == '__main__':
    body, lid = build_body(), build_lid()
    assert body.is_watertight and lid.is_watertight
    assert pieces(body) == 1, 'body has floating pieces'
    assert pieces(lid) == 1, 'lid has floating pieces'
    os.makedirs(OUT, exist_ok=True)
    save('backpack-body.stl', to_bed_body(body))
    save('backpack-lid.stl', to_bed_lid(lid))

    both = union([body, lid])
    print(f'assembled: x {both.bounds[0][0]:.1f}..{both.bounds[1][0]:.1f}, y {both.bounds[0][1]:.1f}..{both.bounds[1][1]:.1f}, '
          f'z {both.bounds[0][2]:.1f}..{both.bounds[1][2]:.1f}  ->  {both.extents.round(1)} mm; '
          f'stands {TOP + VELCRO:.1f} mm off the console back incl. {VELCRO} mm velcro')

    print('checks:')
    s = standins()
    def expect_clear(a_name, a, b_name, b, tol=0.5):
        v = overlap(a, b)
        print(f'  {a_name} vs {b_name}: overlap {v:.2f} mm3')
        assert v < tol, (a_name, b_name, v)
    for part_name, part in (('body', body), ('lid', lid)):
        for k in ('battery', 'board', 'esp_plug', 'battery_plug_side', 'battery_plug_end', 'wiring_bay',
                  'console', 'cart_keepout', 'cable_coil'):
            expect_clear(part_name, part, k, s[k])
    expect_clear('body', body, 'lid', lid)
    expect_clear('esp_plug', s['esp_plug'], 'battery_plug_side', s['battery_plug_side'])
    expect_clear('esp_plug', s['esp_plug'], 'battery', s['battery'])
    expect_clear('cable_coil', s['cable_coil'], 'board', s['board'])
    flat = standins(tilt=0.0)['battery_plug_side']
    expect_clear('body', body, 'battery_plug_side (no tilt)', flat)
    expect_clear('lid', lid, 'battery_plug_side (no tilt)', flat)
    short = standins(plug_l=25.0)
    expect_clear('esp_plug 25', short['esp_plug'], 'battery_plug_side 25', short['battery_plug_side'])
    # battery really is gripped: a cylinder 0.4 mm over the bore must collide with the grip bands
    fat = cyl('y', BORE_D / 2 + 0.2, BAT_STOP_Y, TUBE_Y1, AX_X, AX_Z)
    assert overlap(body, fat) > 50, 'bore too loose'
    assert both.bounds[0][0] >= XL - 1e-6 and both.bounds[1][0] <= XR + 1e-6, 'wider than the console'
    assert both.bounds[0][1] >= 26.0 and both.bounds[1][1] <= GBC_L
    # hump clearance: lowest point of the body over the hump zone
    v = body.vertices
    over = v[(v[:, 1] > PAD_Y1 + 0.05)]
    gap = over[:, 2].min() - (-VELCRO + HUMP_H)
    print(f'  gap between underside and a {HUMP_H} mm hump: {gap:.2f} mm (relief starts at y={PAD_Y1}, hump at y={HUMP_Y0})')
    assert gap >= HUMP_MARGIN - 1e-6
    print(f'  velcro pad: {GBC_W:.1f} x {PAD_Y1 - Y0:.1f} mm, flat zone of console is y {FLAT_Y0}-{FLAT_Y1}')
    print(f'  battery: stop at y={BAT_STOP_Y:.1f}, top end at y={BAT_TOP_Y:.1f}, exposed {BAT_TOP_Y - TUBE_Y1:.1f} mm, '
          f'port at y={BAT_PORT_Y:.1f}')
    print(f'  pocket: {PKT_Y1 - PKT_Y0:.1f} x {PKT_X1 - PKT_X0:.1f} x {PKT_TOP - Z_FLOOR:.1f} deep; '
          f'bay {BAY_X1 - BAY_X0:.1f} x {YEND - ENDWALL_T - PKT_Y0:.1f} x {WALL_TOP - Z_FLOOR:.1f} high; '
          f'{WALL_TOP - PKT_TOP:.1f} mm above the tray for cable')
    print(f'  cable coil lap at {CABLE_R} mm bend radius: {s["coil_lap_length"]:.0f} mm per lap; '
          f'room beyond ESP32 plug: {YEND - ENDWALL_T - ESP_PLUG_Y1:.1f} mm')
    print('print overhangs (after orienting for the bed):')
    overhang_report('body', to_bed_body(body))
    overhang_report('lid', to_bed_lid(lid))

    # previews
    grey, blue, green, red, orange, tan = (150, 150, 155), (70, 110, 200), (60, 160, 90), (200, 70, 60), (230, 150, 40), (200, 180, 140)
    guts = [(s['battery'], green), (s['board'], blue), (s['esp_plug'], red), (s['battery_plug_side'], red)]
    stack([shade([(body, grey)], (0.45, -0.5, -0.75)),
           shade([(body, grey)] + guts + [(s['cable_coil'], orange)], (0.45, 0.55, -0.7)),
           shade([(body, grey), (lid, tan)] + guts[:1] + guts[3:], (-0.5, -0.45, -0.7))],
          os.path.join(HERE, 'backpack-preview-top.png'))
    stack([shade([(body, grey), (lid, tan), (s['battery'], green)], (0.4, -0.5, 0.75)),
           shade([(body, grey), (lid, tan), (s['battery'], green), (s['console'], (225, 215, 120))], (1, 0.0, 0.05), (900, 380)),
           shade([(to_bed_body(body), grey)], (0.5, 0.7, -0.45), (600, 700)),
           shade([(to_bed_lid(lid), tan)], (0.5, 0.6, -0.6), (600, 500))],
          os.path.join(HERE, 'backpack-preview-under.png'))
    col = [(body, (0, 0, 0)), (lid, (170, 110, 0)), (s['battery'], (0, 140, 60)), (s['board'], (40, 80, 200)),
           (s['esp_plug'], (210, 40, 40)), (s['battery_plug_side'], (210, 40, 40)), (s['console'], (150, 150, 150)),
           (s['cable_coil'], (230, 150, 40))]
    stack([section(col, 1, 45.0, title='y=45: pad zone, battery stop end, board + wiring bay'),
           section(col, 1, 75.0, title='y=75: over the hump'),
           section(col, 1, BAT_PORT_Y, title=f'y={BAT_PORT_Y:.1f}: battery plug entering the bay'),
           section(col, 2, USB_Z, (900, 640), title=f'z={USB_Z:.1f}: plan at USB connector height'),
           section(col, 2, WALL_TOP - 4, (900, 640), title=f'z={WALL_TOP - 4:.1f}: plan through the cable layer'),
           section(col, 0, AX_X, (900, 330), title='x=battery axis: long section'),
           section(col, 0, PKT_CX, (900, 330), title='x=board centre: long section')],
          os.path.join(HERE, 'backpack-preview-sections.png'))
