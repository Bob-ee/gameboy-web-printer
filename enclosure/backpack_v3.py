"""Backpack v3: a compact "pod" at the top of the Game Boy Color's back. Run: .venv/bin/python enclosure/backpack_v3.py

FRAME (same as backpack.py / backpack_v2.py / gbc-back-heightmap.json), looking at the BACK of the console, top edge up:
  x = across the console, 0 = centre, +x = link-port / volume-wheel side (your RIGHT when you look at the back)
  y = mm DOWN from the console's top edge
  z = out of the back, towards you; z = 0 is the pack's velcro face, the console's flat back is at z = -VELCRO
(x right, y down, z towards the viewer) is a LEFT-handed set of axes. The real, right-handed object is
P = (x, -y, z). STL files are written as proper rotations of P (see to_bed_*), and check_handedness() reloads
them from disk to prove it.

LAYOUT
  bar     battery lies crosswise over the flat zone, directly over the velcro pad (as v2).
  saddle  the ESP32 stands ON EDGE against the bar's lower flank, pins pointing at the bar; the two pin rows
          straddle the tube (they sit where the round tube leaves room), so the board adds only 25.6 mm below
          the bar's axis. The whole pack ends at y = 70: all of the hump, the AA door and the fingers' part
          of the back stay bare console.
  fin     the battery's USB-C port is on its side wall, so the plug has to stick out radially: it lies along
          the back on the link-port edge, under a low rounded fin (roof, inboard wall and end wall; no floor,
          open to the side) that is part of the lid. Its inboard wall needs support when the lid is printed.
  lid     one L-shaped cover (roof + face + toe + fin). It drops on from behind 2 mm low and is pushed 2 mm
          towards the bar: a ridge along the foot of its face slides 1.6 mm into a groove in the front of the
          floor (holds it down) and its upper edge clicks over a bead next to the bar (holds it there). To
          open, push it 2 mm down the console with two thumbnails in the notches at the seam. Nothing of it
          is underneath the plug, so it comes off with the pack on the console and the plug in the battery.
Everything that faces the console is cut from the scanned height map (K = offset surface), not from planes.
Both parts are prisms along x with eased ends: body prints standing on its -x end, lid on its +x end.
"""
import os, sys, json
import numpy as np
import trimesh
import manifold3d as m3
from shapely.geometry import Point, Polygon, box, MultiPolygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from backpack import prism_y, extrude, box3, union, cut, overlap, pieces, _fix   # helpers only
from backpack import prism_x as _prism_x
from fitcheck_raster import raster

OUT = os.path.join(HERE, 'stl')

# ---- parts (README "Measured parts" + fit tests) ---------------------------------------------------
BATTERY_D, BATTERY_L = 24.5, 77.9
BORE_D, BORE_EASE = 24.8, 0.4                      # tested grip bore (8 mm ring); bore is BORE_EASE larger everywhere but the two grip bands
GRIP = 8.0                                         # length of each grip band (same as the test ring)
PORT_FROM_END = 4.4                                # battery USB-C port centre from its top end (side wall)
POCKET_L, POCKET_W, POCKET_H = 49.0, 26.5, 13.2    # tested ESP32 tray (pins down, board resting on its pin tips)
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8
USB_OVERHANG = 1.6                                 # connector past the board end (board + connector = 50)
PIN_ROW_OUT, PIN_ROW_IN = 12.7, 10.16              # header plastic: 0.9 in row spacing, 2.54 wide (pins 24 mm outside to outside)
PIN_LEN = 8.5                                      # ASSUMED: PCB underside to pin tips (12.8 total - 1.6 PCB - 2.7 parts); +-0.5 does not matter here
PLUG_W, PLUG_T = 13.0, 8.0                         # USB-C plug body
# >>> MEASURE YOUR PLUG before printing the lid: from the face that meets the socket to the end of the strain-relief boot. <<<
PLUG_L = 30.0                                      # the fin is PLUG_L + WIRE_TURN + 1.4 long; every mm here is a mm of fin
WIRE_TURN = 6.0                                    # room behind the boot for the three wires to turn back
PLUG_ENV = 13.0                                    # port orientation on the battery is NOT confirmed: the slot takes the plug either way (13 x 13)
CABLE_D, LINK_D = 4.0, 4.0
SPLICE = (15.0, 10.0, 25.0)                        # splice + resistors: x, radial, z
BATTERY_G, BOARD_G, PIGTAIL_G, SPLICE_G = 90.0, 10.0, 6.0, 6.0   # ASSUMED masses (not weighed)
PLA = 1.24 * 0.9                                   # g/cm3 x fill factor (walls are mostly solid)

# ---- console ---------------------------------------------------------------------------------------
G, GX0, NX, NY = 0.5, -40.0, 160, 268
HMAP = np.load(os.path.join(HERE, 'gbc-back-heightmap.npy')).astype(float)
HSRC = np.load(os.path.join(HERE, 'gbc-back-heightmap-source.npy'))
H_FLAT = json.load(open(os.path.join(HERE, 'gbc-back-heightmap.json')))['flat_back_level_mm']
XS, YS = GX0 + (np.arange(NX) + 0.5) * G, (np.arange(NY) + 0.5) * G
VELCRO, VELCRO_MIN = 3.0, 2.0
HALF_W = 77.9 / 2
FLAT = (-32.5, 32.0, 26.5, 60.0)                   # flat zone x0, x1, y0, y1
CART_Y = 26.5                                      # cartridge / Game Boy Camera keep-out: everything above this line
DOOR = (-30.0, 30.0, 73.0, 113.0)                  # AA battery door (estimated surface)
FRONT_T = 7.6                                      # front shell below the seam (so that v1 = 57.1 overall, as fitcheck measured)
V1_TOTAL, V1_Y = 57.1, (27.5, 127.6)

# ---- contour (underside) ---------------------------------------------------------------------------
CLEAR, CLEAR_DOOR = 1.8, 2.3                       # air between the underside and the scan on 3 mm velcro (0.8 / 1.3 left on 2 mm)
PORT_WRAP = 0.5                                    # over the link port (x > 36, y < 40) the skirt goes only this far below the flat back
EDGE_EASE = 1.5                                    # the skirt's lower outer edge at both ends is cut back at 45 deg by this much
CLOSE_R, DILATE_R = 3.5, 1.0                       # bridge pockets/recesses smaller than 7 mm; 1 mm sideways clearance on slopes
WRAP = 2.5                                         # the skirt follows the shoulders down to this far below the flat back, no further
PAD = (-31.5, 31.5, 26.0, 58.5)                    # velcro face (z = 0); the pack itself starts at y 27.2, so the face is y 27.2..58.5
DOOR_RELIEF_Z = 7.5                                # the fin's inboard wall stops this high (level with the plug's underside) where it crosses the door's edge

# ---- bar -------------------------------------------------------------------------------------------
WALL = 1.5
R_BORE, R_OUT = BORE_D / 2, BORE_D / 2 + WALL      # 12.4 / 13.9
FLOOR = 1.2
Z_AX = POCKET_W / 2 + FLOOR                        # 14.45: the board pocket's lower edge sits on a 1.2 floor above the pad
Y_AX = 27.2 + R_OUT                                # 41.1: bar starts 0.7 mm below the cartridge keep-out
CAP_T, BAT_SLACK, RIM = 2.6, 0.2, 1.0              # -x end cap; battery end play; tube runs RIM past the battery at +x
BAR_L = CAP_T + BATTERY_L + BAT_SLACK + RIM        # 81.7
X0, XE = -BAR_L / 2, BAR_L / 2                     # pack ends (+-40.85; the console is +-38.95)
BAT_X0 = X0 + CAP_T
BAT_X1 = BAT_X0 + BATTERY_L
PORT_X = BAT_X1 - PORT_FROM_END
PUSH_D = 16.0                                      # push-out hole in the cap
END_R0, END_R1 = 3.0, 2.4                          # end rounding: -x end (starts at 45 deg so it prints on the bed), +x rim

# ---- saddle (coordinates relative to the battery axis: yr = y - Y_AX, zr = z - Z_AX) ----------------------
ROOF = 1.6
ZR_TOP = POCKET_W / 2 + ROOF                       # 14.65: top of the pack above the axis
PIN_CH = 9.6                                       # |zr| where the pin channels start (pin rows are at 10.16..12.7)
YR_PIN = 10.1                                      # pin-tip floor: just outside the tube at |zr| = PIN_CH
LID_PAD = 0.7                                      # pads on the lid; pin floor to pads = 13.2 = tested tray depth
YR_LID = YR_PIN + POCKET_H + LID_PAD               # 24.0 inner face of the lid
FACE_T = 2.2                                       # thicker than the roof: it is the spring that keeps the foot in its groove
YR_FACE = YR_LID + FACE_T                          # 25.6 outer face
CORNER_R = 3.0                                     # roof/face edge (the wall follows it round inside: 1.5 thick)
TOE_L, TOE_Z, TOE_R = 3.0, 2.4, 0.9                             # cove at the foot of the face (part of the lid)
END_WALL = 1.8
PK_X0 = X0 + END_WALL
PK_X1 = PK_X0 + POCKET_L
YR_SEAM, FIT = 7.4, 0.15                           # roof seam; general clearance between lid and body
SEAT = 0.15                                        # air between the lid's roof and the body it lies on
BEAD_H, CATCH_DEG = 0.55, 45.0                     # snap bead on the body next to the bar (0.40 of it catches); 45 deg so a push opens it
CURB_Z, HINGE_D, FOOT_OUT = 2.8, 1.6, 0.45         # hold-down: curb at the front of the floor (body) with a 1.6 deep groove; ridge at the foot of the lid
SLIDE_FIT = 0.2                                    # per side between ridge and groove (ridge 0.7 in a 1.1 groove)
LID_TRAVEL = 2.0                                   # the lid moves this far down the console to unhook, then lifts off the back
SCOOP_X, SCOOP_L, SCOOP_YR = (-15.0, 15.0), 14.0, 4.4   # two thumbnail notches in the body at the roof seam: push the lid's edge from here
USB_YR = YR_PIN + BOARD_H - 1.6 - 0.25             # USB-C centre: between 'shell top = board top' (12.8) and '1.6 above the PCB' (ASSUMED)
USB_SLOT = (10.6, 5.6)                             # opening in the -x end wall (along z, along y): 0.85 mm either way for the 3.2 mm shell
USB_CBORE = (13.6, 8.4, 0.8)                       # counterbore outside it so the plug's body seats (z, y, depth)

# ---- fin (plug cover, part of the lid) ----------------------------------------------------------------
SOCK_X0 = PORT_X - PLUG_ENV / 2 - 0.6              # inboard edge of the plug bay (0.6 mm beside the plug)
SOCK_ZR = (-PLUG_ENV / 2 - 0.2, PLUG_ENV / 2 + 0.2)   # the plug's 13 x 13 envelope; the wires use whichever 5 mm of it the 8 x 13 plug leaves free
YR_PLUG_END = BATTERY_D / 2 + PLUG_L               # 42.25
YR_SOCK_END = YR_PLUG_END + WIRE_TURN
FIN_WALL_X, FIN_ROOF, FIN_END = 1.6, 1.6, 1.4      # inboard wall (hides plug and wires from the hand side), roof, end wall
FIN_X0 = SOCK_X0 - FIN_WALL_X
YR_FIN = YR_SOCK_END + FIN_END                     # 49.65 -> y = 90.75
FIN_R = 1.5
LINK_YR, LINK_Z, LINK_HOLE = 12.5, FLOOR + 2.4, 4.8   # link-cable slot at the +x end, between the bar's foot and the sill
LINK_PINCH = (3.6, 3.0)                               # the last 3 mm of the slot is this narrow: a 4 mm cable is pinched when pressed in
SILL_Z = Z_AX - PLUG_ENV / 2 - 0.45                   # sill under the plug at the +x end (body)
BEAD_X = (PK_X0 + 3.0, SOCK_X0 - 2.0)                 # bead and ridge stop short of the ends: the ends of their grooves locate the lid along x
HINGE_X = (PK_X0, PK_X1 - 2.0)                        # ridge and groove run along the board only (the wiring bay keeps its full depth)

# ---- details on the lid ---------------------------------------------------------------------------------
# NodeMCU-32S positions are from the usual board layout, NOT measured on the owner's (USB-C) board: check before printing.
BTN_FROM_USB_END, BTN_OFF, BTN_HOLE = 4.5, 8.0, (3.0, 5.0)   # BOOT / EN: mm from the board's USB end, mm either side of centre, slot (x, z) until measured
LED_FROM_USB_END = 14.5                                 # centre of the light grille (LED is somewhere between the buttons and the module)
LED_SLOTS, LED_SLOT, LED_PITCH = 5, (1.4, 9.0), 3.2     # count, (x, z) size, pitch along x
TEXT, PX, PY, DEBOSS = 'PARTY PRINT', 0.9, 1.0, 0.4
LINK_PLUG_PROUD = 3.0                                   # ASSUMED: the link plug's body stands this far above the port's surround

_arc = lambda cy, cz, r, a0, a1, n=24: [(cy + r * np.cos(t), cz + r * np.sin(t)) for t in np.radians(np.linspace(a0, a1, n))]
A = lambda yr, zr: (Y_AX + yr, Z_AX + zr)
def rbox(yr0, zr0, yr1, zr1):
    return box(Y_AX + yr0, Z_AX + zr0, Y_AX + yr1, Z_AX + zr1)
def big(p):
    return max(p.geoms, key=lambda g: g.area) if hasattr(p, 'geoms') else p

# ---- contour from the height map ------------------------------------------------------------------------
PADC = 7                                            # grid padded by 3.5 mm each side in x (the pack is wider than the scan grid)
XSP = GX0 - PADC * G + (np.arange(NX + 2 * PADC) + 0.5) * G

def _disc(r_mm):
    k = int(np.ceil(r_mm / G))
    return [(j, i) for j in range(-k, k + 1) for i in range(-k, k + 1) if (i * i + j * j) * G * G <= r_mm * r_mm + 1e-9]

def _filt(a, offs, op, fill):
    out = a.copy()
    p = np.pad(a, 12, constant_values=fill)
    for j, i in offs:
        out = op(out, p[12 + j:12 + j + a.shape[0], 12 + i:12 + i + a.shape[1]])
    return out

def contour():
    """Underside target U(x, y) in pack z: the scan, closed over small pockets, grown 1 mm sideways, lifted by the
    clearance; flat (z = 0) over the velcro pad; never more than WRAP below the flat back; at most 45 deg in x so
    both parts print standing on end. Returns (U, pad mask, measured mask) on the padded grid."""
    h = np.pad(np.where(np.isfinite(HMAP), HMAP, -50.0), ((0, 0), (PADC, PADC)), constant_values=-50.0)
    src = np.pad(HSRC, ((0, 0), (PADC, PADC)))
    closed = _filt(_filt(h, _disc(CLOSE_R), np.maximum, -50.0), _disc(CLOSE_R), np.minimum, 50.0)
    grown = _filt(np.maximum(closed, h), _disc(DILATE_R), np.maximum, -50.0)
    door = _filt((src == 2).astype(float), _disc(1.5), np.maximum, 0.0) > 0
    u = grown - H_FLAT - VELCRO + np.where(door, CLEAR_DOOR, CLEAR)
    gx, gy = np.meshgrid(XSP, YS)
    u = np.maximum(u, -VELCRO - WRAP + np.clip(np.abs(gx) - (XE - EDGE_EASE), 0, EDGE_EASE))     # wrap limit, eased at the two ends
    u = np.where((gx > 36.0) & (gy < 40.0), np.maximum(u, -VELCRO - PORT_WRAP), u)               # stay off the link plug's body
    relief = (gx > FIN_X0 - 2.5) & (gx < DOOR[1] + 0.5) & (gy > DOOR[2] - 0.5) & (gy < 95)
    u = np.where(relief, np.maximum(u, DOOR_RELIEF_Z), u)
    pad = (gx > PAD[0]) & (gx < PAD[1]) & (gy > PAD[2]) & (gy < PAD[3])
    u = np.where(pad, 0.0, u)
    for k in range(1, 14):                           # 45 deg cone along x (only ever raises the surface)
        u = np.maximum(u, np.maximum(np.roll(u, k, 1), np.roll(u, -k, 1)) - k * G)
    return u, pad, np.pad(HSRC == 1, ((0, 0), (PADC, PADC)))

def heightfield_solid(xs, ys, ztop, zbot=-45.0):
    """Watertight solid under a height field (as backpack_v2.console_solid)."""
    ny, nx = ztop.shape
    gx, gy = np.meshgrid(xs, ys)
    top = np.c_[gx.ravel(), gy.ravel(), ztop.ravel()]
    bot = top.copy(); bot[:, 2] = zbot
    idx = np.arange(nx * ny).reshape(ny, nx)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    n = nx * ny
    f = [np.c_[a, b, c], np.c_[a, c, d], np.c_[a, c, b] + n, np.c_[a, d, c] + n]
    for e in (idx[0, :], idx[:, -1], idx[-1, ::-1], idx[::-1, 0]):
        p, q = e[:-1], e[1:]
        f += [np.c_[p, q + n, q], np.c_[p, p + n, q + n]]
    m = trimesh.Trimesh(np.vstack([top, bot]), np.vstack(f), process=False)
    if m.volume < 0:
        m.invert()
    assert m.is_volume, 'height-field solid'
    return m

def console_solid(velcro):
    return heightfield_solid(XS, YS, np.where(np.isfinite(HMAP), HMAP, -8.0) - H_FLAT - velcro)

U, PADMASK, MEASURED = contour()
def under_solid():
    """K: everything the pack must stay out of (below the contour)."""
    return heightfield_solid(XSP, YS, U, -30.0)

# ---- 2D profiles (y, z) -----------------------------------------------------------------------------------
DISC = Point(Y_AX, Z_AX).buffer(R_OUT, 64)
_lobe = rbox(0, -8, YR_FACE, ZR_TOP).buffer(-CORNER_R).buffer(CORNER_R, 16)
_tc = Y_AX + YR_FACE + TOE_L - TOE_R                                                             # the toe's upper edge is rounded too
_cove = Polygon([A(YR_FACE - 0.5, -40)] + [(Y_AX + YR_FACE - 0.5, TOE_Z + TOE_L - TOE_R)] +
                _arc(_tc, TOE_Z + TOE_L - TOE_R, TOE_L - TOE_R, 180, 270) + _arc(_tc, TOE_Z - TOE_R, TOE_R, 90, 0, 8)[1:] + [(Y_AX + YR_FACE + TOE_L, -40)])
POD = unary_union([DISC.union(_lobe).convex_hull, box(Y_AX - R_OUT, -8, Y_AX + YR_FACE, Z_AX + 1), _cove]).intersection(box(0, -8, 200, 99))
# body / lid split
_zr = POCKET_W / 2                                                                               # 13.25: underside of the roof
_bb = _zr - SEAT                                                                                 # top of the body where the roof lies on it
_cr = BEAD_H / np.tan(np.radians(CATCH_DEG))
BUMP = Polygon([A(8.2, _bb), A(8.2 + _cr, _bb + BEAD_H), A(8.5 + _cr, _bb + BEAD_H), A(8.1 + LID_TRAVEL - 0.1, _bb)])   # catch, flat, long ramp
_yb = Y_AX + YR_LID + FOOT_OUT - FIT                                                             # front face of the floor and curb
_yl = _yb + FIT                                                                                  # the lid's foot, facing it
CURB = box(_yb - HINGE_D - 1.25, FLOOR - 0.01, _yb, CURB_Z).difference(Polygon([(_yb - HINGE_D - 1.26, CURB_Z - 0.8), (_yb - HINGE_D - 1.26, CURB_Z + 0.01), (_yb - HINGE_D - 0.45, CURB_Z + 0.01)]))
_gz = (0.70, 0.70 + 0.7 + 2 * SLIDE_FIT)                                                         # groove 1.1 high
HGROOVE = box(_yb - HINGE_D, _gz[0], _yb + 0.1, _gz[1])                                          # in the front of the curb
HRIDGE = Polygon([(_yl + 0.05, _gz[0] + SLIDE_FIT), (_yl - HINGE_D + 0.5, _gz[0] + SLIDE_FIT), (_yl - HINGE_D + 0.2, _gz[0] + SLIDE_FIT + 0.25),
                  (_yl - HINGE_D + 0.2, _gz[1] - SLIDE_FIT - 0.25), (_yl - HINGE_D + 0.5, _gz[1] - SLIDE_FIT), (_yl + 0.05, _gz[1] - SLIDE_FIT)])
NOSE_LOW = box(Y_AX + YR_LID - FIT - 0.01, -9, _yb, FLOOR)                                       # the floor runs FOOT_OUT further out than the pocket
LREG = unary_union([rbox(YR_SEAM, _zr, 200, 200), rbox(YR_LID, -200, 200, 200)]).difference(box(Y_AX + YR_LID - 1, -200, _yl, CURB_Z + 0.2))   # lid
LREG_BODY = unary_union([rbox(YR_SEAM - 0.25, _bb, 200, 200), rbox(YR_LID - FIT, -200, 200, 200)]).difference(NOSE_LOW)
CAV = unary_union([rbox(YR_PIN, -POCKET_W / 2, 60, POCKET_W / 2 + 1), rbox(0, -PIN_CH, 60, PIN_CH)]).difference(DISC)
BODY2D = POD.difference(LREG_BODY).difference(CAV).difference(Point(Y_AX, Z_AX).buffer(R_BORE, 64))
ENDSTRIP = rbox(0, SOCK_ZR[1], YR_LID + 0.1, POCKET_W / 2 + 0.1).difference(unary_union([
    BODY2D.buffer(FIT), Point(Y_AX, Z_AX).buffer(R_OUT + 0.3, 64), rbox(-5, _zr - 0.4, YR_SEAM, 99)]))                     # closes the +x end above the plug (lid)
_fin = box(Y_AX + YR_FACE - 0.6, -8, Y_AX + YR_FIN, Z_AX + SOCK_ZR[1] + FIN_ROOF)
_fc = (Y_AX + YR_FIN - CORNER_R, Z_AX + SOCK_ZR[1] + FIN_ROOF - CORNER_R)
FIN2D = _fin.intersection(unary_union([box(0, -8, _fc[0], 99), box(0, -8, 200, _fc[1]), Point(*_fc).buffer(CORNER_R, 16)]))
# the walls follow the two rounded edges round on the inside (otherwise the corner would be 0.5 mm thin)
_lc = A(YR_FACE - CORNER_R, ZR_TOP - CORNER_R)
LID_FILL = box(_lc[0], _lc[1], Y_AX + YR_LID + 0.1, Z_AX + POCKET_W / 2 + 0.1).difference(Point(*_lc).buffer(CORNER_R - 1.5, 16)).buffer(-0.04).buffer(0.06, 4)
FIN_FILL = box(_fc[0], _fc[1], Y_AX + YR_SOCK_END + 0.1, Z_AX + SOCK_ZR[1] + 0.1).difference(Point(*_fc).buffer(CORNER_R - 1.5, 16)).buffer(-0.04).buffer(0.06, 4)

# ---- solids ---------------------------------------------------------------------------------------------
def prism_x(shape_yz, x0, x1):
    """Extrude a (y, z) profile along x; a profile in several pieces gives several prisms (slivers under 0.02 mm2 dropped)."""
    geoms = [g for g in getattr(shape_yz, 'geoms', [shape_yz]) if g.area > 0.02]
    return union([_prism_x(g, x0, x1) for g in geoms])

def tube(x0, x1, r, n=128):
    m = trimesh.creation.cylinder(radius=r, height=x1 - x0, sections=n)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))
    m.apply_translation(((x0 + x1) / 2, Y_AX, Z_AX))
    return m

def loft(profile, stations):
    """One smooth solid through insets of `profile` (a polygon without holes): stations = [(x, inset), ...] with x rising.
    Every ring has the same vertices, moved in along their mitred normals, so the rounded ends are real surfaces, not steps."""
    import mapbox_earcut
    from shapely.geometry.polygon import orient
    ring = np.array(orient(profile, 1.0).exterior.coords)[:-1]
    ring = ring[np.r_[True, np.linalg.norm(np.diff(ring, axis=0), axis=1) > 1e-6]]
    if np.linalg.norm(ring[0] - ring[-1]) < 1e-6:
        ring = ring[:-1]
    e = np.roll(ring, -1, 0) - ring
    nrm = np.c_[e[:, 1], -e[:, 0]] / np.linalg.norm(e, axis=1)[:, None]              # outward normal of edge i (ring is counter-clockwise)
    npv = np.roll(nrm, 1, 0)
    mit = (nrm + npv) / np.maximum(1 + (nrm * npv).sum(1), 0.3)[:, None]
    n = len(ring)
    verts = np.vstack([np.c_[np.full(n, x), ring - d * mit] for x, d in stations])
    faces = []
    i = np.arange(n); j = (i + 1) % n
    for k in range(len(stations) - 1):
        a, b = k * n, (k + 1) * n
        faces += [np.c_[a + i, a + j, b + j], np.c_[a + i, b + j, b + i]]
    cap0 = mapbox_earcut.triangulate_float64(verts[:n, 1:], np.array([n], np.uint32)).reshape(-1, 3)
    cap1 = mapbox_earcut.triangulate_float64(verts[-n:, 1:], np.array([n], np.uint32)).reshape(-1, 3)
    faces += [cap0[:, ::-1], cap1 + (len(stations) - 1) * n]
    m = trimesh.Trimesh(verts, np.vstack(faces), process=False)
    if m.volume < 0:
        m.invert()
    assert m.is_volume, 'loft'
    return m

def eased(profile, x0, x1, r0, r1, bull0=True, bull1=True, n=10):
    """Prism of `profile` along x with rounded ends. bull: the quarter round starts at 45 deg (so it prints on the bed
    without overhang and leaves a soft 135 deg edge); otherwise a full quarter round."""
    st = []
    for t in np.radians(np.linspace(45 if bull0 else 0, 90, n)):
        st.append((x0 + r0 * ((np.sqrt(0.5) if bull0 else 1.0) - np.cos(t)), r0 * (1 - np.sin(t))))
    for t in np.radians(np.linspace(90, 45 if bull1 else 0, n)):
        st.append((x1 - r1 * ((np.sqrt(0.5) if bull1 else 1.0) - np.cos(t)), r1 * (1 - np.sin(t))))
    return loft(profile, st)

TEXT_BOXES = []
def text_shape():
    TEXT_BOXES.clear()
    font = {'P': '11110 10001 10001 11110 10000 10000 10000', 'A': '01110 10001 10001 11111 10001 10001 10001',
            'R': '11110 10001 10001 11110 10100 10010 10001', 'T': '11111 00100 00100 00100 00100 00100 00100',
            'Y': '10001 10001 01010 00100 00100 00100 00100', 'I': '01110 00100 00100 00100 00100 00100 01110',
            'N': '10001 11001 10101 10011 10001 10001 10001', ' ': ' '.join(['00000'] * 7)}
    w = len(TEXT) * 6 - 1
    xc, yr0 = (PK_X0 + FIN_X0) / 2, 11.6
    px = []
    for n, ch in enumerate(TEXT):
        for r, row in enumerate(font[ch].split()):
            for c, bit in enumerate(row):
                if bit == '1':
                    x = xc - w * PX / 2 + (n * 6 + c) * PX
                    y = Y_AX + yr0 + r * PY
                    px.append(box(x - 0.01, y - 0.01, x + PX + 0.01, y + PY + 0.01))
                    TEXT_BOXES.append((x - 0.01, y - 0.01, x + PX + 0.01, y + PY + 0.01))
    return unary_union(px)

def text_solid(z0, z1):
    """The mark as one small box per pixel, for cutting into the roof."""
    text_shape()
    parts = []
    for b in TEXT_BOXES:
        parts.append(box3(b[0], b[1], z0, b[2], b[3], z1))
    return union(parts)

def outer_solid():
    return eased(POD, X0, XE, END_R0, END_R1)

def fin_solid():
    return eased(FIN2D, FIN_X0, XE, FIN_R, END_R1, bull0=False)

BTN_X = PK_X0 + (POCKET_L - BOARD_L) / 2 + BTN_FROM_USB_END
LED_X = PK_X0 + (POCKET_L - BOARD_L) / 2 + LED_FROM_USB_END

def build(K=None):
    K = K or under_solid()
    outer = outer_solid()
    # ---- body
    cuts = [K,
            prism_x(LREG_BODY, PK_X0, XE + 1),
            prism_x(CAV, PK_X0, XE + 1),
            tube(BAT_X0, XE + 1, R_BORE),                                                    # grip bore
            tube(BAT_X0 + GRIP, BAT_X1 - 2.5 * GRIP, R_BORE + BORE_EASE / 2),                # relieved between the two 8 mm bands ...
            tube(BAT_X1 - 1.5 * GRIP, XE + 1, R_BORE + BORE_EASE / 2),                       # ... and from the second band to the open end
            tube(X0 - 1, BAT_X0 + 1, PUSH_D / 2, 64),                                        # push-out hole
            box3(SOCK_X0, Y_AX, Z_AX - PLUG_ENV / 2 - 0.2, XE + 1, Y_AX + 20, Z_AX + PLUG_ENV / 2 + 0.2),   # plug slot in the tube
            box3(X0 - 1, Y_AX + USB_YR - USB_SLOT[1] / 2, Z_AX - USB_SLOT[0] / 2, PK_X0 + 1, Y_AX + USB_YR + USB_SLOT[1] / 2, Z_AX + USB_SLOT[0] / 2),
            box3(X0 - 1, Y_AX + USB_YR - 0.2 - USB_CBORE[1] / 2, Z_AX - USB_CBORE[0] / 2, X0 + USB_CBORE[2], Y_AX + USB_YR - 0.2 + USB_CBORE[1] / 2, Z_AX + USB_CBORE[0] / 2)]
    zs0, zs1 = Z_AX + _zr + 0.1, Z_AX + ZR_TOP + 0.5
    for xc in SCOOP_X:                                                                         # thumbnail notches; 45 deg at the end that prints last
        cuts.append(prism_y(Polygon([(xc - SCOOP_L / 2, zs0), (xc + SCOOP_L / 2, zs0), (xc + SCOOP_L / 2 + (zs1 - zs0), zs1), (xc - SCOOP_L / 2, zs1)]),
                            Y_AX + SCOOP_YR, Y_AX + YR_SEAM - 0.2))
    sill = prism_y(Polygon([(XE - 0.05 - (SILL_Z - FLOOR), FLOOR - 0.01), (XE - 0.05, FLOOR - 0.01), (XE - 0.05, SILL_Z)]),
                   Y_AX + LINK_YR + LINK_HOLE / 2, Y_AX + YR_LID - FIT)                         # 45 deg underneath as printed
    bead = prism_x(BUMP.union(box(BUMP.bounds[0], BUMP.bounds[1] - 0.3, BUMP.bounds[2], BUMP.bounds[1] + 0.01)), *BEAD_X)
    curb = cut(prism_x(CURB, HINGE_X[0] - 0.01, HINGE_X[1]), [prism_x(HGROOVE, HINGE_X[0] - 1, HINGE_X[1] + 1)])
    ys = Y_AX + LINK_YR + LINK_HOLE / 2                                                      # sill side of the cable slot
    pw = LINK_HOLE - LINK_PINCH[0]
    pinch = extrude(Polygon([(XE - LINK_PINCH[1] - pw, ys + 0.01), (XE - LINK_PINCH[1], ys - pw), (XE - 0.05, ys - pw), (XE - 0.05, ys + 0.01)]), 4.6, FLOOR - 0.01)
    body = union([cut(outer, cuts + [prism_x(HGROOVE, HINGE_X[0], HINGE_X[1] + 0.25)]), sill, bead, curb, pinch])
    # ---- lid
    lx0 = PK_X0 + 0.2
    shell = trimesh.boolean.intersection([outer, prism_x(LREG, lx0, XE + 1)], engine='manifold')
    stop = prism_y(Polygon([(PK_X1, Z_AX + POCKET_W / 2 + 0.1), (PK_X1, Z_AX + POCKET_W / 2 - 1.75), (PK_X1 + 1.85, Z_AX + POCKET_W / 2 + 0.1)]),
                   Y_AX + 16.5, Y_AX + YR_LID + 0.1)
    yp = Y_AX + YR_LID                                                                         # pads, with 45 deg under the end that prints first
    pads = [extrude(Polygon([(x0, yp + 0.1), (x1 + LID_PAD + 0.1, yp + 0.1), (x1, yp - LID_PAD), (x0, yp - LID_PAD)]), 2 * h, Z_AX - h)
            for x0, x1, h in ((PK_X1 - 16.0, PK_X1 - 5.0, 4.0), (PK_X0 + 6.5, PK_X0 + 9.5, 9.0))]
    lid = union([shell, fin_solid(), prism_x(ENDSTRIP, XE - 1.6, XE - 0.02), stop, prism_x(LID_FILL, lx0, XE - 0.5), prism_x(HRIDGE, lx0 + 0.3, HINGE_X[1])] + pads)
    lcuts = [K,
             prism_x(BUMP.buffer(SEAT, join_style=2), BEAD_X[0] - 0.25, BEAD_X[1] + 0.25),       # groove for the snap bead
             box3(SOCK_X0, Y_AX + YR_LID - 1.0, -9, XE + 1, Y_AX + YR_SOCK_END, Z_AX + SOCK_ZR[1]),   # plug bay: open underneath and to the side
             text_solid(Z_AX + ZR_TOP - DEBOSS, Z_AX + ZR_TOP + 1)]
    fill = prism_x(FIN_FILL, SOCK_X0 - 0.1, XE - 0.5)
    for sg in (-1, 1):                                                                        # BOOT / EN slots
        lcuts.append(box3(BTN_X - BTN_HOLE[0] / 2, Y_AX + YR_LID - 1, Z_AX + sg * BTN_OFF - BTN_HOLE[1] / 2,
                          BTN_X + BTN_HOLE[0] / 2, Y_AX + YR_FACE + 1, Z_AX + sg * BTN_OFF + BTN_HOLE[1] / 2))
    for k in range(LED_SLOTS):                                                                # light grille over the LED
        x = LED_X + (k - (LED_SLOTS - 1) / 2) * LED_PITCH
        lcuts.append(box3(x - LED_SLOT[0] / 2, Y_AX + YR_LID - 1, Z_AX - LED_SLOT[1] / 2, x + LED_SLOT[0] / 2, Y_AX + YR_FACE + 1, Z_AX + LED_SLOT[1] / 2))
    lid = union([cut(lid, lcuts), fill])
    return body, lid

def build_feel(K=None):
    """Outer shape in one piece with the real contoured underside, hollowed, plus a 3 mm block where the velcro goes."""
    K = K or under_solid()
    pad = Polygon([(PAD[2] + 1, 0.5), (PAD[3] - 1, 0.5), (PAD[3] - 1, -VELCRO), (PAD[2] + 1, -VELCRO)])
    n = 15
    spacer = [prism_x(pad, PAD[0] + 1, PAD[1] - 1 - VELCRO)] + \
             [prism_x(Polygon([(PAD[2] + 1, 0.5), (PAD[3] - 1, 0.5), (PAD[3] - 1, -VELCRO * (n - k) / n), (PAD[2] + 1, -VELCRO * (n - k) / n)]),
                      PAD[1] - 1 - VELCRO + k * VELCRO / n - 0.01, PAD[1] - 1 - VELCRO + (k + 1) * VELCRO / n) for k in range(n)]
    shell = cut(union([outer_solid(), fin_solid()]), [K])
    hollow = [tube(X0 - 1, XE + 1, R_BORE - 0.3),
              prism_x(big(CAV.intersection(rbox(YR_PIN, -POCKET_W / 2 + 0.3, YR_LID, POCKET_W / 2 - 0.3))), PK_X0 + 2, XE + 1),
              box3(SOCK_X0, Y_AX + YR_LID - 1, -9, XE + 1, Y_AX + YR_SOCK_END, Z_AX + SOCK_ZR[1])]
    return union([cut(shell, hollow)] + spacer)

# ---- stand-ins --------------------------------------------------------------------------------------------
def rb3(x0, x1, yr0, yr1, zr0, zr1):
    return box3(x0, Y_AX + yr0, Z_AX + zr0, x1, Y_AX + yr1, Z_AX + zr1)

def standins():
    s = {}
    s['battery'] = tube(BAT_X0, BAT_X1, BATTERY_D / 2)
    bx0 = PK_X0 + (POCKET_L - BOARD_L) / 2
    bx1 = bx0 + BOARD_L
    pcb0 = YR_PIN + PIN_LEN
    top = YR_PIN + BOARD_H
    s['board'] = union([rb3(bx0, bx1, pcb0, pcb0 + 1.6, -BOARD_W / 2, BOARD_W / 2),                          # PCB
                        rb3(bx0 + 1, bx1 - 1, YR_PIN, pcb0 + 0.1, PIN_ROW_IN, PIN_ROW_OUT),                  # pin rows
                        rb3(bx0 + 1, bx1 - 1, YR_PIN, pcb0 + 0.1, -PIN_ROW_OUT, -PIN_ROW_IN),
                        rb3(bx0, bx1, pcb0 + 1.5, top, -10.5, 10.5),                                         # parts on top (module, regulator, buttons)
                        rb3(bx0, bx1, pcb0 + 1.5, pcb0 + 1.6 + 1.2, -BOARD_W / 2, BOARD_W / 2),              # solder joints along the edges
                        rb3(bx0 - USB_OVERHANG, bx0 + 6, USB_YR - 1.6, USB_YR + 1.6, -4.5, 4.5)])            # USB-C connector
    e, hw, ht = PLUG_ENV / 2, PLUG_W / 2, PLUG_T / 2
    r0, stub = BATTERY_D / 2 + 0.2, rb3(PORT_X - 2, PORT_X + 2, YR_PLUG_END - 0.5, YR_PLUG_END + 2.5, -2, 2)
    s['battery_plug'] = union([rb3(PORT_X - e, PORT_X + e, r0, YR_PLUG_END, -e, e), stub])            # envelope: either way round + jacketed stub
    s['plug_a'] = rb3(PORT_X - ht, PORT_X + ht, r0, YR_PLUG_END, -hw, hw)                             # port slot across the battery (expected)
    s['plug_b'] = rb3(PORT_X - hw, PORT_X + hw, r0, YR_PLUG_END, -ht, ht)                             # port slot along the battery (the wires start at the stub)
    turn = lambda x0, x1, z0, z1: rb3(x0, x1, YR_PLUG_END + 0.2, YR_SOCK_END - 0.2, z0, z1)          # wires turn round behind the plug
    s['pigtail_a'] = union([turn(SOCK_X0 + 0.15, PORT_X + 2, -3, 3), rb3(SOCK_X0 + 0.15, PORT_X - ht - 0.1, YR_LID - 5, YR_SOCK_END - 0.2, -3, 3)])
    s['pigtail_b'] = union([turn(PORT_X - 3, PORT_X + 3, -2, ht + 1.2), rb3(PORT_X - 3, PORT_X + 3, YR_LID - 5, YR_PLUG_END + 1.3, ht + 0.1, e)])   # stays out of the fin's inside corner
    sx1 = SOCK_X0 - 0.4
    s['splice'] = rb3(sx1 - SPLICE[0], sx1, R_OUT + 0.05, R_OUT + 0.05 + SPLICE[1], -SPLICE[2] / 2 - 0.3, SPLICE[2] / 2 - 0.3)       # 0.3 low: clear of the lid's inside corner
    lk = trimesh.creation.cylinder(radius=LINK_D / 2, segment=[[sx1 + 0.5, Y_AX + LINK_YR, LINK_Z - 0.2], [XE + 12, Y_AX + LINK_YR, LINK_Z - 0.2]], sections=24)
    s['link_cable'] = lk
    zl = -H_FLAT - VELCRO                                                # seam plane in pack z
    edge = HMAP[rj(28.0):rj(38.5), ci(37.0):]                                                # the port's surround in the scan
    surround = np.nanmax(np.where(np.isfinite(np.roll(edge, -1, 1)), np.nan, edge)) - H_FLAT - VELCRO   # outermost scanned cell of each row
    s['link_plug'] = box3(HALF_W - 0.5, 27.0, zl - 6.0, HALF_W + 32.0, 39.5, surround + LINK_PLUG_PROUD)   # ASSUMED: body 3 mm proud of the surround
    s['link_surround_z'] = surround
    s['flash_plug'] = union([rb3(X0 - PLUG_L, X0 + USB_CBORE[2] - 0.05, USB_YR - 0.2 - PLUG_T / 2, USB_YR - 0.2 + PLUG_T / 2, -PLUG_W / 2, PLUG_W / 2),
                             rb3(X0 - 0.1, bx0 - USB_OVERHANG + 0.05, USB_YR - 1.3, USB_YR + 1.3, -4.2, 4.2)])     # plug tongue through the end wall
    s['cart_keepout'] = box3(-70, -60, -45, 70, CART_Y, 90)
    s['console'] = console_solid(VELCRO)
    s['console_2mm'] = console_solid(VELCRO_MIN)
    return s

# ---- print orientation ------------------------------------------------------------------------------------
# P = (x, -y, z) is the real right-handed object. Each STL is R @ P with R a proper rotation (det +1):
R_BODY = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)      # body: print z = +x  (stands on its -x end)
R_LID = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)      # lid:  print z = -x  (stands on its +x end)
FLIP = np.diag([1.0, -1.0, 1.0])                                 # design (left-handed) -> P

def to_bed(m, R):
    assert abs(np.linalg.det(R) - 1) < 1e-9
    p = trimesh.Trimesh((m.vertices @ FLIP.T) @ R.T, m.faces[:, ::-1], process=False)     # one reflection (FLIP) -> flip facets once
    shift = -p.bounds[0]
    p.apply_translation(shift)
    assert p.volume > 0
    return p, shift

def from_bed(p, R, shift):
    """Inverse of to_bed for a mesh loaded from disk: back to the design frame."""
    v = ((p.vertices - shift) @ R) @ FLIP        # R^-1 = R^T; (v @ R) applies R^T
    return trimesh.Trimesh(v, p.faces[:, ::-1], process=False)

def grids(meshes, xs=XS):
    tri = np.vstack([m.triangles for m in meshes])
    x0 = xs[0] - G / 2
    lo = raster(tri, 0, 1, 2, x0, 0.0, G / 2, len(xs) * 2, NY * 2, 'min').reshape(NY, 2, len(xs), 2)
    hi = raster(tri, 0, 1, 2, x0, 0.0, G / 2, len(xs) * 2, NY * 2, 'max').reshape(NY, 2, len(xs), 2)
    with np.errstate(all='ignore'):
        return np.nanmin(lo, axis=(1, 3)), np.nanmax(hi, axis=(1, 3))

def to_manifold(m):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))

def wall_thickness(m, n=30000, seed=1):
    """Sample the surface; from each point look straight into the material and measure to the far side. Only counts
    where the far face is roughly parallel (a wall), not where a rounded or chamfered edge is clipped.
    Returns (points, thickness) for the samples that are walls."""
    man = to_manifold(m)
    pts, fid = trimesh.sample.sample_surface(m, n, seed=seed)
    nrm = m.face_normals[fid]
    out_p, out_t = [], []
    for p, nv in zip(pts, nrm):
        hits = man.ray_cast(tuple(p - nv * 0.02), tuple(p - nv * 40.0))
        if hits and np.dot(np.array(hits[0].normal), nv) < -0.8:
            out_p.append(p); out_t.append(hits[0].distance * 39.98 + 0.02)
    return np.array(out_p), np.array(out_t)

def inside(man, p):
    """Is point p inside the solid? (parity of surface crossings along a skew ray)"""
    return len(man.ray_cast(tuple(p), (p[0] + 311.0, p[1] + 173.0, p[2] + 257.0))) % 2 == 1

PRINT = {}
def print_check(pm, px=0.2, layer=0.2, allow=2):
    """Slice the part as printed. For every layer: the area with nothing under it (beyond `allow` pixels of overhang), how much
    of that spans between supported material along the better of the two axes (a bridge), and the rest (needs support)."""
    from PIL import Image, ImageDraw, ImageFilter
    man = to_manifold(pm)
    ext = pm.extents
    w, h = int(ext[0] / px) + 8, int(ext[1] / px) + 8
    def mask_at(z):
        acc = np.zeros((h, w), bool)
        for poly in man.slice(z).to_polygons():
            im = Image.new('1', (w, h), 0)
            ImageDraw.Draw(im).polygon([((p_[0] / px) + 4, (p_[1] / px) + 4) for p_ in poly], fill=1)
            acc ^= np.asarray(im)
        return acc
    def bridged(un, sup):
        tot, longest = 0, 0
        for row_u, row_s in zip(un, sup):
            if not row_u.any():
                continue
            e = np.flatnonzero(np.diff(np.r_[0, row_u.astype(np.int8), 0]))
            for a, b in zip(e[::2], e[1::2]):
                if a > 0 and b < len(row_u) and row_s[a - 1] and row_s[b]:
                    tot += b - a; longest = max(longest, b - a)
        return tot, longest
    prev = mask_at(layer / 2)
    out = dict(first=prev.sum() * px * px, unsup=0.0, bridge=0.0, cant=0.0, span=0.0, worst=(0.0, 0.0))
    for k in range(1, int(ext[2] / layer)):
        cur = mask_at((k + 0.5) * layer)
        grown = np.asarray(Image.fromarray(prev).filter(ImageFilter.MaxFilter(2 * allow + 1)))
        un = cur & ~grown
        if un.any():
            sup = cur & grown
            (b1, s1), (b2, s2) = bridged(un, sup), bridged(un.T, sup.T)
            bt, sp = (b1, s1) if b1 >= b2 else (b2, s2)
            c = (un.sum() - bt) * px * px
            out['unsup'] += un.sum() * px * px; out['bridge'] += bt * px * px; out['cant'] += c; out['span'] = max(out['span'], sp * px)
            if c > out['worst'][0]:
                out['worst'] = (c, (k + 0.5) * layer)
        prev = cur
    return out

def ci(x): return int(np.floor((x - GX0) / G))
def cip(x): return int(np.floor((x - XSP[0] + G / 2) / G))
def rj(y): return int(np.floor(y / G))

def save(name, m, R):
    assert m.is_watertight, name + ' is not watertight'
    assert pieces(m) == 1, name + ' is not one solid'
    p, shift = to_bed(m, R)
    p.export(os.path.join(OUT, name))
    print(f'  {name}: {p.extents.round(1)} mm as printed, watertight, one solid, {m.volume / 1000:.1f} cm3 (~{m.volume / 1000 * PLA:.0f} g)')
    return shift

# deliberate thin spots (x0, x1, y0, y1, z0, z1, allowed minimum, what)
def thin_ok():
    zt = Z_AX + ZR_TOP
    return [(PK_X0, PK_X1, _yb - 3.2, _yb + 1.0, -9, CURB_Z + 0.1, 0.5, 'hold-down: ridge at the foot of the lid and the groove it sits in'),
            (BTN_X - 3, BTN_X + 3, _yb - 0.5, _yb + 3, CURB_Z, CURB_Z + 1.3, 0.9, 'between a BOOT/EN slot and the recess for the curb'),
            (PK_X0, FIN_X0, Y_AX + 11, Y_AX + 19.5, zt - 1.5, zt + 0.1, min(ROOF - DEBOSS, PX) - 0.05, 'debossed mark (1.0 skin under it, 0.9 ridges between pixels)'),
            (PK_X0, XE, Y_AX + YR_SEAM - 0.1, Y_AX + 10.4, zt - 2.1, zt + 0.1, 0.6, 'snap: nose of the lid, roof over the groove (1.1, flexes), bead'),
            (PK_X0, XE, 0, Y_AX + YR_LID, -9, FLOOR + 0.05, 1.15, 'floor over the velcro pad'),
            (XE - 1.8, XE + 0.1, 0, 200, -9, 99, 0.6, 'rounded rim at the +x end'),
            (X0 - 0.1, X0 + 2.2, Y_AX + YR_FACE, 200, -9, TOE_Z + 0.1, 0.6, 'toe where it rounds into the -x end'),
            (X0 - 0.1, X0 + 2.2, Y_AX + USB_YR, Y_AX + YR_FACE + 0.1, Z_AX - 7.5, Z_AX + 7.5, 0.5, 'rim between the USB counterbore and the rounded end'),
            (X0 - 0.1, PK_X0 + 0.1, Y_AX + USB_YR - 5, Y_AX + USB_YR + 4.5, Z_AX - 7.5, Z_AX + 7.5, END_WALL - USB_CBORE[2] - 0.05, 'end wall round the USB opening, behind the counterbore')]

def text_reads(stl):
    """Chirality test that uses nothing but the STL as a slicer sees it (right-handed) and the bitmap of the mark:
    find the debossed floor, lay the bitmap on it the way a person outside the part would read it (reading
    direction x up = towards the reader) and return the share of pixels that land on debossed floor. A mirror
    image cannot score 100 % whichever way up it is tried."""
    text_shape()
    q = np.array([((b[0] + b[2]) / 2, -(b[1] + b[3]) / 2) for b in TEXT_BOXES])           # reader frame: x = reading direction, y = up
    q -= q.mean(0)
    target = len(q) * PX * PY
    nrm, ar, tri = stl.face_normals, stl.area_faces, stl.triangles
    best = 0.0
    for k in range(3):
        for sg in (1.0, -1.0):
            sel = nrm[:, k] * sg > 0.999
            lev = np.round(tri[sel][:, 0, k], 2)
            for v in np.unique(lev):
                on = np.where(sel)[0][lev == v]
                if abs(ar[on].sum() - target) > 0.06 * target:
                    continue
                n = np.zeros(3); n[k] = sg                                               # outward normal of the debossed floor = towards the reader
                cen = (stl.triangles_center[on] * ar[on][:, None]).sum(0) / ar[on].sum()
                d = stl.triangles_center[on] - cen
                w, vec = np.linalg.eigh((d * ar[on][:, None]).T @ d)
                for rs in (1.0, -1.0):
                    r = vec[:, -1] * rs                                                  # long axis of the mark = reading direction (either sign)
                    u = np.cross(n, r)                                                   # r x u = n: right-handed for the reader
                    pts = cen + q[:, :1] * r + q[:, 1:] * u
                    a, b, c = tri[on][:, 0], tri[on][:, 1], tri[on][:, 2]
                    hit = np.zeros(len(pts), bool)
                    for i, pt in enumerate(pts):
                        s0 = np.einsum('ij,j->i', np.cross(b - a, pt - a), n); s1 = np.einsum('ij,j->i', np.cross(c - b, pt - b), n); s2 = np.einsum('ij,j->i', np.cross(a - c, pt - c), n)
                        hit[i] = (((s0 >= -1e-6) & (s1 >= -1e-6) & (s2 >= -1e-6)) | ((s0 <= 1e-6) & (s1 <= 1e-6) & (s2 <= 1e-6))).any()
                    best = max(best, hit.mean())
    return best

def check_handedness(shifts, Utgt):
    """Reload the exported STLs, undo the print rotation (a proper rotation, det +1) and put them on the scan."""
    print('handedness (STLs reloaded from disk):')
    # 1. which side of the SCAN is the link-port side? The volume-wheel opening (y 43.5..52) exists only on that side.
    band = slice(rj(46.0), rj(51.0))
    open_pos, open_neg = np.isnan(HMAP[band, ci(38.3)]).mean(), np.isnan(HMAP[band, ci(-38.3)]).mean()
    print(f'  scan: side wall missing at y 46..51 (volume wheel): +x {open_pos:.0%}, -x {open_neg:.0%} -> link/volume side of the height map is +x')
    assert open_pos > 0.9 and open_neg < 0.1
    # 2. frames
    for nm, R in (('body', R_BODY), ('lid', R_LID)):
        assert abs(np.linalg.det(R) - 1) < 1e-9 and abs(np.linalg.det(FLIP) + 1) < 1e-9
    ex, ey, ez = FLIP @ [1, 0, 0], FLIP @ [0, 1, 0], FLIP @ [0, 0, 1]     # design axes drawn in P
    assert np.allclose(np.cross([1, 0, 0], [0, 1, 0]), [0, 0, 1]) and np.allclose(ex, [1, 0, 0]) and np.allclose(ey, [0, -1, 0]) and np.allclose(ez, [0, 0, 1])
    print('  frames: P = (right, up, towards you) looking at the back is right-handed; STL = R @ P with det R = +1 for both parts')
    parts = {}
    for nm, R in (('body', R_BODY), ('lid', R_LID)):
        p = trimesh.load(os.path.join(OUT, f'backpack3-{nm}.stl'))
        assert p.is_watertight and p.volume > 0, nm + ': STL facets point inwards'
        parts[nm] = from_bed(p, R, shifts[nm])
    res = {}
    for tag, sx in (('as exported', 1.0), ('mirror image', -1.0)):
        ms = [trimesh.Trimesh(m.vertices * [sx, 1, 1], m.faces if sx > 0 else m.faces[:, ::-1], process=False) for m in parts.values()]
        lo_b, lo_l = grids(ms[:1], XSP)[0], grids(ms[1:], XSP)[0]
        lo = np.fmin(lo_b, lo_l)
        plugbay = (np.abs(XSP)[None, :] > SOCK_X0 - 0.5) & (YS[:, None] > Y_AX + YR_LID - 1.5)      # no floor there: nothing to compare (both sides masked)
        foot = np.isfinite(lo)
        d = np.where(plugbay, 0.0, np.where(np.isfinite(lo_b), lo_b - Utgt[0], lo_l - Utgt[1]))
        cons = np.pad(HMAP, ((0, 0), (PADC, PADC)), constant_values=np.nan) - H_FLAT - VELCRO
        gap = lo - cons
        fin = foot & (YS[:, None] > Y_AX + YR_FACE + TOE_L + 1)
        res[tag] = dict(fit=np.nanmean(np.abs(d[foot])), bad=(np.abs(d[foot]) > 0.3).mean(), finx=XSP[np.where(fin)[1]].mean(),
                        door=(gap[fin & (XSP[None, :] < DOOR[1]) & (YS[:, None] > DOOR[2])]).min(), mans=[to_manifold(m) for m in ms])
        print(f'  {tag}: underside vs contour cut from the scan: mean |error| {res[tag]["fit"]:.2f} mm, {res[tag]["bad"]:.0%} of cells off by more than 0.3; '
              f'fin (plug) centred at x {res[tag]["finx"]:+.1f}')
    r = res['as exported']
    assert r['fit'] < 0.1 and r['bad'] < 0.03, 'exported parts do not sit on the scan contour'
    assert r['finx'] > 25, 'battery plug / fin is not on the link-port (+x) side'
    slot = np.array([XE - 0.8, Y_AX + LINK_YR, LINK_Z]); usb = np.array([X0 + 0.9, Y_AX + USB_YR, Z_AX])
    in_any = lambda p: any(inside(mm, p) for mm in r['mans'])
    assert not in_any(slot) and in_any(slot * [-1, 1, 1]), 'link-cable slot is not at the +x end'
    assert not in_any(usb) and in_any(usb * [-1, 1, 1] + [0, 0, 9.0]), 'USB opening is not at the -x end'
    print('  placed on the scan: link-cable slot open at the +x (link-port) end, ESP32 USB opening at the -x end, fin on +x: OK')
    # 3. independent of all the frame algebra above: is the raw STL a mirror image? The debossed mark tells.
    raw = trimesh.load(os.path.join(OUT, 'backpack3-lid.stl'))
    mir = trimesh.Trimesh(raw.vertices * [-1, 1, 1], raw.faces[:, ::-1], process=False)
    ok_raw, ok_mir = text_reads(raw), text_reads(mir)
    print(f'  "{TEXT}" on the lid STL, read from outside as a slicer shows it: {ok_raw:.0%} of its pixels in place; on a mirror image of that STL: {ok_mir:.0%}')
    assert ok_raw > 0.99 and ok_mir < 0.9, 'lid STL is mirrored (or the test cannot tell)'
    print('  honest limit: the back is nearly left-right symmetric under this pack (a mirrored print would miss the contour in only '
          f'{res["mirror image"]["bad"]:.0%} of cells), so the contour cannot prove handedness. The proof is: (1) the lid STL carries readable text, so it is not '
          'a mirror image; (2) body and lid come out of the same model through proper rotations and mate; (3) placed on the scan by those rotations, '
          'the plug fin and cable slot are on the side where the scan has the link-port and volume-wheel openings.')

def v2_profiles():
    """Thickness of the v2 pack (and v2 with its cable and plugs) on the same grid, from backpack_v2.py."""
    import backpack_v2 as v2
    b2, l2, s2 = v2.build_body(), v2.build_lid(), v2.standins()
    _, t = grids([b2, l2])
    _, tc = grids([b2, l2, s2['cable_spool'], s2['esp_plug'], s2['battery_plug_side']])
    return t, tc

if __name__ == '__main__':
    np.seterr(all='ignore')
    os.makedirs(OUT, exist_ok=True)
    K = under_solid()
    body, lid = build(K)
    feel = build_feel(K)
    print('parts:')
    shifts = {'body': save('backpack3-body.stl', body, R_BODY), 'lid': save('backpack3-lid.stl', lid, R_LID),
              'feel': save('backpack3-feel-test.stl', feel, R_LID)}
    json.dump({'note': 'design = FLIP @ R^T @ (stl - shift); see backpack_v3.py to_bed/from_bed', 'FLIP': FLIP.tolist(),
               'body': {'R': R_BODY.tolist(), 'shift': shifts['body'].tolist()}, 'lid': {'R': R_LID.tolist(), 'shift': shifts['lid'].tolist()},
               'feel-test': {'R': R_LID.tolist(), 'shift': shifts['feel'].tolist()}}, open(os.path.join(OUT, 'backpack3-placement.json'), 'w'), indent=1)
    s = standins()
    both = union([body, lid])
    b = both.bounds
    print(f'  assembled: x {b[0][0]:.2f}..{b[1][0]:.2f}, y {b[0][1]:.1f}..{b[1][1]:.1f}, z {b[0][2]:.1f}..{b[1][2]:.1f} -> {both.extents.round(1)} mm '
          f'(console is +-{HALF_W}; bar ends stand {XE - HALF_W:.2f} mm past each side)')

    print('clearance checks (overlap volume, mm3; limit 0.5):')
    def clear(an, a, bn, b_, tol=0.5):
        v = overlap(a, b_)
        assert v < tol, (an, bn, v)
        return f'{bn} {v:.2f}'
    names = ('battery', 'board', 'battery_plug', 'pigtail_a', 'pigtail_b', 'splice', 'link_cable', 'link_plug', 'flash_plug', 'cart_keepout', 'console', 'console_2mm')
    for pn, p in (('body', body), ('lid', lid)):
        print(f'  {pn}: ' + ', '.join(clear(pn, p, k, s[k]) for k in names if not (pn == 'body' and k == 'link_cable')))
    pinch = overlap(body, s['link_cable'])
    print(f'  body vs link_cable: {pinch:.2f} (deliberate: a 4.0 mm cable is pinched in the last {LINK_PINCH[1]} mm of a {LINK_PINCH[0]} mm slot)')
    assert 0.3 < pinch < 6.0
    print('  body vs lid: ' + clear('body', body, 'lid', lid).split()[-1])
    pairs = [('battery', 'battery_plug'), ('battery', 'board'), ('battery', 'splice'), ('battery', 'pigtail_a'), ('battery', 'pigtail_b'), ('board', 'splice'),
             ('board', 'battery_plug'), ('board', 'pigtail_a'), ('splice', 'battery_plug'), ('plug_a', 'pigtail_a'), ('plug_b', 'pigtail_b'), ('battery_plug', 'link_cable'),
             ('pigtail_a', 'link_cable'), ('battery_plug', 'console_2mm'), ('battery_plug', 'cart_keepout'), ('flash_plug', 'console_2mm'), ('flash_plug', 'link_plug'),
             ('link_cable', 'console_2mm'), ('battery_plug', 'link_plug')]
    print('  between stand-ins: ' + ', '.join(f'{a_}/{clear(a_, s[a_], b_, s[b_])}' for a_, b_ in pairs))
    # lid off / on with the pack on the console and the plug in the battery: push it LID_TRAVEL down the console (its
    # upper edge rides over the bead), then lift it off the back
    inner = ('battery_plug', 'pigtail_a', 'pigtail_b', 'board', 'splice', 'battery', 'link_cable', 'console', 'console_2mm')
    body_nb = cut(body, [box3(BEAD_X[0] - 1, Y_AX + 8.0, Z_AX + _bb + 0.01, BEAD_X[1] + 1, Y_AX + 10.2, Z_AX + _zr + 1.0)])      # body without its snap bead
    def moved(dy, dz):
        m = lid.copy(); m.apply_translation((0, dy, dz)); return m
    for dy, dz in [(0.5, 0), (1.0, 0), (1.5, 0), (LID_TRAVEL, 0)] + [(LID_TRAVEL, t) for t in (0.5, 1.5, 4.0, 9.0, 16.0, 30.0)]:
        m = moved(dy, dz)
        for k in inner:
            clear('lid moved %g, %g' % (dy, dz), m, k, s[k])
        clear('lid moved %g, %g' % (dy, dz), m, 'body', body_nb)
    catch = overlap(moved(0.4, 0), body)
    assert catch > 1.5, 'the snap bead does not hold the lid'
    for dx in (-0.6, 0.6):
        assert overlap(lid, trimesh.Trimesh(body.vertices + [dx, 0, 0], body.faces, process=False)) > 0.05, 'lid is not located along x'
    for dv in ([0, 0, 0.5], [0, -0.5, 0], [0, 0, -0.5]):
        assert overlap(lid, trimesh.Trimesh(body.vertices - dv, body.faces, process=False)) > 0.3, ('closed lid is free to move', dv)
    print(f'  lid: comes off by {LID_TRAVEL} mm down the console, then straight off the back (10 steps checked against body, board, plug, wires, console on 2 and 3 mm velcro). '
          f'As a rigid part it is blocked up, down and towards the bar; down the console only the bead holds it ({catch:.1f} mm3 in the way of a 0.4 mm move).')
    # fits between lid and body, measured on the meshes (smallest gap anywhere, and at the two sliding fits)
    mb, ml = to_manifold(body), to_manifold(lid)
    gap_all = mb.min_gap(ml, 1.0)
    win = lambda x0, y0, z0, x1, y1, z1: to_manifold(box3(x0, y0, z0, x1, y1, z1))
    g_foot = (mb ^ win(-30, _yb - 3, 0.2, 0, _yb + 1, 2.2)).min_gap(ml ^ win(-30, _yb - HINGE_D - 0.3, 0.2, 0, _yb - 0.05, 2.2), 1.0)
    g_roof = (mb ^ win(-30, Y_AX + 7.5, Z_AX + _zr - 1, 0, Y_AX + 12, Z_AX + _zr + 1)).min_gap(ml ^ win(-30, Y_AX + 7.5, Z_AX + _zr - 1, 0, Y_AX + 12, Z_AX + _zr + 1), 1.0)
    print(f'  fits: smallest gap between lid and body anywhere {gap_all:.2f} mm; ridge in its groove {g_foot:.2f} per side; roof on its seat / bead in its groove {g_roof:.2f}')
    assert gap_all >= 0.145 and g_foot >= SLIDE_FIT - 0.01
    # how hard is it held? Beam estimate, lid as an L (roof L1, face L2) 79 mm wide; the member that has to bend is named
    wl, L1, L2 = XE - PK_X0 - 0.2, YR_FACE - CORNER_R / 2 - 8.2, POCKET_W + ROOF / 2 - 1.0
    eng, lift = HINGE_D - 0.2 - FIT, BEAD_H - SEAT
    ramp = np.arctan(BEAD_H / (BUMP.bounds[2] - (Y_AX + 8.5 + _cr)))
    print(f'  retention estimate (roof {ROOF} x {L1:.0f} mm, face {FACE_T} x {L2:.0f} mm, {wl:.0f} wide; friction 0.2..0.4; printed snaps vary, treat as +-50 %):')
    for mat, E in (('PLA 3.3 GPa', 3300.0), ('PETG 2.0 GPa', 2000.0)):
        EIr, EIf = E * wl * ROOF ** 3 / 12, E * wl * FACE_T ** 3 / 12
        k_foot = 3 / (L2 ** 2 * (L2 / EIf + L1 / EIr))               # foot pushed outward, upper edge held by the bead
        k_nose = 3 / (L1 ** 2 * (L1 / EIr + L2 / EIf))               # upper edge lifted, foot held in its groove
        N = k_nose * lift
        opn = [N * (mu + np.tan(np.radians(CATCH_DEG))) / (1 - mu * np.tan(np.radians(CATCH_DEG))) for mu in (0.2, 0.4)]
        cls = [N * (mu + np.tan(ramp)) / (1 - mu * np.tan(ramp)) for mu in (0.2, 0.4)]
        print(f'    {mat}: foot leaves its groove only if the face bows out {eng:.2f} mm = {k_foot * eng:.0f} N at the toe ({k_foot:.0f} N/mm); '
              f'bead lifts the upper edge {lift:.2f} mm = {N:.0f} N; push to open {opn[0]:.0f}..{opn[1]:.0f} N, to close {cls[0]:.0f}..{cls[1]:.0f} N')
    # battery grip: length of bore that is actually at the tested diameter, measured on the mesh
    xs_b = np.arange(BAT_X0 + 0.125, XE, 0.25)
    ang = np.radians(np.arange(0, 360, 10))
    rfree = np.array([min([h[0].distance * 16.0 for h in [mb.ray_cast((x, Y_AX, Z_AX), (x, Y_AX + 16 * np.cos(a), Z_AX + 16 * np.sin(a))) for a in ang] if h] or [99]) for x in xs_b])
    tight = rfree < R_BORE + 0.08
    edges = np.flatnonzero(np.diff(np.r_[0, tight.astype(int), 0]))
    bands = [(xs_b[a] - 0.125, xs_b[b_ - 1] + 0.125) for a, b_ in zip(edges[::2], edges[1::2])]
    print(f'  battery bore measured on the mesh: {tight.sum() * 0.25:.1f} mm at the tested {BORE_D} mm (' + ', '.join(f'x {a:.1f}..{b_:.1f}' for a, b_ in bands) +
          f'), {BORE_D + BORE_EASE} elsewhere; free radius never under {rfree.min():.2f}')
    assert len(bands) == 2 and all(abs((b_ - a) - GRIP) < 0.3 for a, b_ in bands) and rfree.min() > R_BORE - 0.02, 'grip bands are not two tested-length bands'
    assert b[0][1] >= CART_Y + 0.5, 'too close to the cartridge'
    print(f'  nearest point to the cartridge keep-out (y {CART_Y}): {b[0][1] - CART_Y:.2f} mm below it')

    print('wall thickness (30000 rays per part, straight through the material; rounded edges are not walls):')
    for nm, m in (('body', body), ('lid', lid)):
        pts, th = wall_thickness(m)
        ok = np.zeros(len(th), bool)
        notes = []
        for x0, x1, y0, y1, z0, z1, lim, what in thin_ok():
            sel = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1) & (pts[:, 2] >= z0) & (pts[:, 2] <= z1) & (th < 1.2 - 0.03) & ~ok
            if sel.any():
                assert th[sel].min() >= lim - 0.03, (nm, what, th[sel].min())
                notes.append(f'{what} {th[sel].min():.2f}')
            ok |= sel
        rest = th[~ok]
        k = np.argmin(rest)
        print(f'  {nm}: thinnest wall {rest.min():.2f} mm at ({pts[~ok][k][0]:.1f}, {pts[~ok][k][1]:.1f}, {pts[~ok][k][2]:.1f}); 1st percentile {np.percentile(rest, 1):.2f}; '
              f'deliberate thin spots: ' + ('; '.join(notes) or 'none'))
        assert rest.min() >= 1.2 - 0.03, (nm, 'wall thinner than 1.2', rest.min(), pts[~ok][k])

    # ---- fit on the scanned surface -----------------------------------------------------------------
    Lo, Hi = grids([body, lid], XSP)
    cons = np.pad(HMAP, ((0, 0), (PADC, PADC)), constant_values=np.nan) - H_FLAT - VELCRO
    gap = Lo - cons
    foot = np.isfinite(Lo)
    onscan = foot & np.isfinite(cons)
    padface = foot & PADMASK & (np.abs(Lo) < 0.02)
    plugbay = (XSP[None, :] > SOCK_X0 - 0.5) & (YS[:, None] > Y_AX + YR_LID - 1.5)     # under the fin there is no floor (the plug lies there)
    skirt = onscan & ~PADMASK & ~plugbay
    inflat = (XSP[None, :] > FLAT[0]) & (XSP[None, :] < FLAT[1]) & (YS[:, None] > FLAT[2]) & (YS[:, None] < FLAT[3])
    good = padface & (np.abs(gap - VELCRO) <= 0.5)
    door = (XSP[None, :] > DOOR[0]) & (XSP[None, :] < DOOR[1]) & (YS[:, None] > DOOR[2]) & (YS[:, None] < DOOR[3])
    meas = skirt & MEASURED & ~door
    print('fit on the scan (3 mm velcro; subtract 1.0 for 2 mm):')
    print(f'  footprint {foot.sum() * G * G:.0f} mm2, y {YS[np.where(foot)[0].min()] - G / 2:.1f}..{YS[np.where(foot)[0].max()] + G / 2:.1f}; '
          f'{onscan.sum() * G * G:.0f} mm2 over the console')
    print(f'  velcro face {padface.sum() * G * G:.0f} mm2, all inside the flat zone: {bool((padface & ~inflat).sum() == 0)}; console within 3 +-0.5 mm under {good.sum() * G * G:.0f} mm2 of it')
    jm, im = np.unravel_index(np.nanargmin(np.where(skirt, gap, np.nan)), gap.shape)
    print(f'  contoured underside ({skirt.sum() * G * G:.0f} mm2 outside the pad): gap min {np.nanmin(gap[skirt]):.2f} at x {XSP[im]:.1f}, y {YS[jm]:.1f}; '
          f'median {np.nanmedian(gap[skirt]):.2f}; 90% below {np.nanpercentile(gap[skirt], 90):.2f}; max {np.nanmax(gap[skirt]):.2f}')
    print(f'    over measured shell only ({meas.sum() * G * G:.0f} mm2): min {np.nanmin(gap[meas]):.2f}, median {np.nanmedian(gap[meas]):.2f}; '
          f'share within 0.5 mm of the {CLEAR} target: {(np.abs(gap[meas] - CLEAR) <= 0.5).mean():.0%} (the rest is where it bridges pockets, wraps the shoulders or is eased to 45 deg for printing)')
    assert np.nanmin(gap[skirt]) >= CLEAR - 0.1 and np.nanmin(gap[onscan]) >= CLEAR - 0.1
    dc = foot & door
    tilt = np.degrees(np.arctan(gap / np.maximum(YS[:, None] - DOOR[2], 0.25)))
    print(f'  AA door (x +-30, y 73..113, 2400 mm2, ESTIMATED surface): the pod is clear of it by {DOOR[2] - (Y_AX + YR_FACE + TOE_L):.1f} mm; the fin\'s inner edge overhangs '
          f'{dc.sum() * G * G:.0f} mm2 of its link-side edge (x {XSP[np.where(dc)[1].min()] - G / 2:.1f}..{DOOR[1]}, y {DOOR[2]}..{YS[np.where(dc)[0].max()] + G / 2:.1f}) '
          f'with {np.nanmin(gap[dc]):.1f}..{np.nanmax(gap[dc]):.1f} mm of air -> the door can swing {np.nanmin(tilt[dc]):.1f} deg about its top edge before it touches the fin')
    assert dc.sum() * G * G < 80 and np.nanmin(tilt[dc]) >= 15.0
    assert YS[np.where(foot & (XSP[None, :] < FIN_X0 - 0.5))[0].max()] + G / 2 <= DOOR[2] - 2.5, 'pod reaches the door'

    check_handedness(shifts, (U, U))

    # ---- ergonomics ---------------------------------------------------------------------------------
    T = Hi[:, PADC:-PADC]
    ZOFF = H_FLAT + VELCRO
    def col(Aa, x):
        return np.nanmax(Aa[:, ci(x - 1.0):ci(x + 1.0) + 1], axis=1)
    T2, T2c = v2_profiles()
    XCOL = (0, -25, 25)
    cons_t = {x: col(HMAP, x) + FRONT_T for x in XCOL}
    prof, prof2, prof2c = {}, {}, {}
    print('ergonomics: thickness of console + pack along the back, mm (2 mm wide strips at x = 0, -25, +25)')
    print('      y:        ' + ''.join(f'{y:>7d}' for y in range(30, 131, 10)))
    for x in XCOL:
        prof[x] = np.where(np.isfinite(col(T, x)), col(T, x) + ZOFF + FRONT_T, cons_t[x])
        prof2[x] = np.where(np.isfinite(col(T2, x)), col(T2, x) + ZOFF + FRONT_T, cons_t[x])
        prof2c[x] = np.where(np.isfinite(col(T2c, x)), col(T2c, x) + ZOFF + FRONT_T, cons_t[x])
        v1 = np.where((YS > V1_Y[0]) & (YS < V1_Y[1]), V1_TOTAL, cons_t[x])
        for tag, arr in (('console', cons_t[x]), ('v1', v1), ('v2', prof2[x]), ('v2+cable', prof2c[x]), ('v3', prof[x])):
            print(f'  x {x:+3d} {tag:>9s}: ' + ''.join(f'{arr[rj(y)]:7.1f}' for y in range(30, 131, 10)))
        r = slice(rj(V1_Y[0]), rj(V1_Y[1]))
        print(f'  x {x:+3d}: max v1 {V1_TOTAL} / v2 {np.nanmax(prof2[x]):.1f} (with cable and plugs {np.nanmax(prof2c[x]):.1f}) / v3 {np.nanmax(prof[x]):.1f}; '
              f'mean over y 27.5..127.6: v1 {V1_TOTAL} / v2 {np.nanmean(prof2c[x][r]):.1f} / v3 {np.nanmean(prof[x][r]):.1f} (bare console {np.nanmean(cons_t[x][r]):.1f}); '
              f'pack ends at y: v1 127.6 / v2 100.5 / v3 {YS[np.where(np.isfinite(col(T, x)))[0].max()] + G / 2:.1f}')
    top = Z_AX + ZR_TOP + ZOFF + FRONT_T
    print(f'  highest point {top:.1f} mm overall (roof, y {Y_AX + 5:.0f}..{Y_AX + YR_FACE - CORNER_R:.0f}); bar crest {Z_AX + R_OUT + ZOFF + FRONT_T:.1f}; fin {Z_AX + SOCK_ZR[1] + FIN_ROOF + ZOFF + FRONT_T:.1f} '
          f'(x {FIN_X0:.1f}..{XE:.1f}, y to {Y_AX + YR_FIN:.1f})')
    above = np.where(foot, Hi + ZOFF - np.where(np.isfinite(cons), cons + ZOFF, 0.0), 0.0)
    ZONES = [(-HALF_W, FIN_X0 - 0.5, Y_AX + YR_FACE + TOE_L + 0.5, 133.5, 'fingers (all of the back below the pod, except the fin strip)', 0.0),
             (FIN_X0 - 0.5, HALF_W + 3, Y_AX + YR_FIN + 0.5, 133.5, 'link-side edge below the fin', 0.0),
             (-HALF_W - 6, -HALF_W - (XE - HALF_W) - 0.3, 0, 133.5, 'power-switch side of the console', 0.0),
             (HALF_W + (XE - HALF_W) + 1.3, HALF_W + 6, 0, 133.5, 'link-port side of the console (beyond the plug)', 0.0)]
    for x0, x1, y0, y1, name, lim in ZONES:
        sel = above[rj(y0):rj(y1), max(cip(x0), 0):min(cip(x1), len(XSP) - 1) + 1]
        mx = float(np.nanmax(sel)) if sel.size else 0.0
        print(f'  zone "{name}" x {x0:.1f}..{x1:.1f}, y {y0:.1f}..{y1:.1f}: pack present: {mx > 0}')
        assert mx <= lim + 1e-6, name
    print(f'  bare console below the pod: {133.5 - (Y_AX + YR_FACE + TOE_L):.1f} mm of its 133.5 mm length, full width except the {XE - FIN_X0:.1f} mm fin strip to y {Y_AX + YR_FIN:.1f}')
    # centre of mass
    items = [(body.center_mass, body.volume / 1000 * PLA, 'body'), (lid.center_mass, lid.volume / 1000 * PLA, 'lid'),
             (s['battery'].center_mass, BATTERY_G, 'battery'), (s['board'].center_mass, BOARD_G, 'board'),
             (s['plug_a'].center_mass, PIGTAIL_G, 'pigtail'), (s['splice'].center_mass, SPLICE_G, 'splice + link cable end')]
    mass = sum(i[1] for i in items)
    com = sum(np.array(i[0]) * i[1] for i in items) / mass
    gj, gi = np.where(good)
    pc = (XSP[gi].mean(), YS[gj].mean())
    print('  masses (battery, board, wiring ASSUMED, not weighed): ' + ', '.join(f'{n} {m:.0f} g' for _, m, n in items) + f' = {mass:.0f} g')
    print(f'  centre of mass x {com[0]:+.1f}, y {com[1]:.1f}, {com[2] + VELCRO:.1f} mm off the back; velcro pad x {PAD[0]}..{PAD[1]}, y {PAD[2]}..{PAD[3]}, '
          f'centroid ({pc[0]:+.1f}, {pc[1]:.1f}) -> offset ({com[0] - pc[0]:+.1f}, {com[1] - pc[1]:+.1f}); {PAD[3] - com[1]:.1f} mm inside the pad\'s lower edge')
    assert PAD[0] + 5 < com[0] < PAD[1] - 5 and PAD[2] + 5 < com[1] < PAD[3] - 5, 'centre of mass is not over the pad'

    print('print check (0.2 mm layers; a layer may overhang the one below by 0.4 mm; what is left over is bridged if it spans between supported material, else it needs support):')
    for nm, m, R in (('body', body, R_BODY), ('lid', lid, R_LID), ('feel-test', feel, R_LID)):
        pm, _ = to_bed(m, R)
        r = print_check(pm)
        need = r['worst'][0] > 20.0            # one layer with more than 20 mm2 hanging in the air; smaller ledges (under 1.5 mm deep) print as they are
        PRINT[nm] = dict(r, need=need)
        print(f'  {nm}: first layer {r["first"]:.0f} mm2; unsupported {r["unsup"]:.0f} mm2 in all, of which bridges {r["bridge"]:.0f} (longest {r["span"]:.1f} mm) and '
              f'cantilever {r["cant"]:.0f} mm2' + (f' (worst layer {r["worst"][0]:.0f} mm2 at {r["worst"][1]:.1f} mm above the bed)' if r['cant'] > 0.5 else '') +
              ('  -> SUPPORTS REQUIRED' if need else '  -> no supports'))
    assert not PRINT['body']['need'], 'the body was support-free; something changed'
    print('  (body: the cantilever is the 1.4 mm ledge round the USB counterbore, 0.9 mm above the bed. Lid and feel test: the fin\'s inboard wall, a slab that starts in mid-air.)')

    if os.environ.get('NOIMG'):
        sys.exit()
    import backpack_v3_images as im3
    im3.render(sys.modules['__main__'], body, lid, feel, s, dict(Lo=Lo, Hi=Hi, gap=gap, foot=foot, good=good, padface=padface, com=com, mass=mass,
                                                              prof=prof, prof2=prof2, prof2c=prof2c, cons_t=cons_t))
