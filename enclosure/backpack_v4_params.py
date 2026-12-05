"""Backpack v4: every number, in one place. Pure Python (numpy only): imported by the build123d model
(backpack_v4.py, run with `cad run`) and by the mesh checks (backpack_v4_check.py, run with ../.venv).

FRAME (unchanged from backpack_v3.py), looking at the BACK of the console, top edge up:
  x  across the console, 0 = centre, +x = link-port side
  y  mm DOWN from the console's top edge
  z  out of the back; z = 0 is the pack's velcro face
Sections are written in (u, v) = (yr, zr) = (y - Y_AX, z - Z_AX): relative to the battery axis.
The CAD model is the real right-handed object: cad = (x, -y, z).
"""
import numpy as np

# ---- kept from v3 (asserted against backpack_v3 in the check script) -------------------------------------
Y_AX, Z_AX = 41.1, 14.45
BATTERY_D, BATTERY_L = 24.5, 77.9
R_BORE, BORE_EASE, WALL = 12.4, 0.4, 1.5
R_OUT = R_BORE + WALL                      # 13.9
GRIP = 8.0
PORT_FROM_END = 4.4
POCKET_L, POCKET_W = 49.0, 26.5
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8
USB_OVERHANG = 1.6
PIN_ROW_OUT, PIN_ROW_IN, PIN_LEN = 12.7, 10.16, 8.5
FLOOR = 1.2
PIN_CH, YR_PIN = 9.6, 10.1
END_WALL = 1.8
X0 = -40.85                                # power-switch end of the pack (the body's bed face)
PK_X0 = X0 + END_WALL
PK_X1 = PK_X0 + POCKET_L
USB_YR = YR_PIN + BOARD_H - 1.6 - 0.25     # 21.05: USB-C centre above the pin floor (ASSUMED, as v3)
VELCRO, VELCRO_MIN = 3.0, 2.0
HALF_W = 77.9 / 2
ZB = -8.0 - Z_AX                           # the body is modelled down to z = -8; the scan contour cuts it

# ---- cable and plugs (MEASURE: see BACKPACK_V3.md) -------------------------------------------------------
CABLE_L = 305.0                            # end to end, metal tip to metal tip
PLUG_L = 38.0                              # metal tip to where the cable starts to flex
PLUG_TIP = 6.5                             # of which inside the socket
PLUG_W, PLUG_T = 13.0, 8.0                 # plug body, wide x thin
CABLE_D = 4.0
BEND_R = 10.0                              # smallest bend radius used anywhere on the route

# ---- battery end cover (bayonet, power-switch end) ------------------------------------------------------
LEDGE = 2.6                                # ring of the body in front of the cover's ears (stands on the bed)
COVER_T = {'A': 2.2, 'B': 2.8, 'C': 3.4}   # slab thickness: takes up the unknown seating depth of the battery's tapered top
COVER_NOM = 'B'
R_SEAT = 12.5                              # bore where the cover sits
R_COVER = 12.3
R_GROOVE, R_EAR = 14.2, 14.0               # blind grooves in the collar / ear tips: 1.5 mm of ear on the ledge
R_COLLAR = 15.6
EAR_HALF, CHAN_HALF = 12.0, 13.5           # deg
PHI_CHAN, PHI_LOCK = 20.0, -14.0           # deg from +y towards +z; the second set is 180 deg round. Locking = 34 deg clockwise seen from outside
X_LEG1 = X0 + LEDGE + COVER_T['C'] + 0.6   # top of the grooves
X_COLLAR1 = X0 + 7.6                       # collar: full radius to here, then 45 deg down to the bar
BAT_SLACK = 0.3
BAT_X0 = X0 + LEDGE + COVER_T[COVER_NOM] + BAT_SLACK
BAT_X1 = BAT_X0 + BATTERY_L                # battery's top end
PORT_X = BAT_X1 - PORT_FROM_END
TOP_D = 20.75                              # ASSUMED diameter of the battery's very top (v3.1 plugs A = 20.0 and B = 21.5 both fitted)
TAPER_L = PORT_FROM_END                    # full diameter by the port
LIP_R = 8.5                                # hole left in the fixed lip at the link end (push the battery out through it)
LIP_GAP = 0.15
LIP_X0 = BAT_X1 + LIP_GAP - (R_BORE + BORE_EASE / 2 - TOP_D / 2)   # 45 deg cone starts here so that a TOP_D top meets it at BAT_X1
XE = LIP_X0 + (R_BORE + BORE_EASE / 2 - LIP_R)           # link end of the pack
WIN_X0, WIN_HALF = PORT_X - 7.2, 7.0       # slot in the bar wall for the battery's plug (open at the link end): either port orientation
# cover details (cover's own frame: th = 0 at an ear, th + PHI_LOCK = phi when locked)
TOOTH_TH = (22.0, 47.0)                    # latch tooth, sits in the vacated entry channel
ARM_TH1 = 105.0                            # arm root
ARM_R = (11.2, R_COVER)                    # arm: 1.1 thick in the plane of the cover
TOOTH_R0, SLIT_R0 = 9.9, 7.7
NUB_H = 2.4

# ---- board (flipped: USB towards the link end) ------------------------------------------------------------
BX0 = PK_X0 + (POCKET_L - BOARD_L) / 2
BX1 = BX0 + BOARD_L
BPLUG_X0 = BX1 + USB_OVERHANG              # face of the board's connector
BPLUG_X1 = BPLUG_X0 + PLUG_L - PLUG_TIP    # end of the board plug's body
BTN_FROM_USB_END, BTN_OFF, BTN_HOLE = 4.5, 8.0, (3.0, 5.0)
LED_FROM_USB_END, LED_SLOTS, LED_SLOT, LED_PITCH = 14.5, 5, (1.4, 9.0), 3.2
BTN_X, LED_X = BX1 - BTN_FROM_USB_END, BX1 - LED_FROM_USB_END

# ---- lid ("hood"): slides along x on two dovetails ----------------------------------------------------------
DECK_V = 14.3                              # body's deck over the bar = floor of the cable space
CAV_H = 4.9                                # cable space height
ROOF_V0 = DECK_V + CAV_H                   # 19.2 underside of the roof
ROOF_T = 1.6
ROOF_V1 = ROOF_V0 + ROOF_T                 # 20.8 -> pack is Z_AX + 20.8 = 35.25 tall
FACE_U0, FACE_T = 26.2, 2.0                # inner face of the lid's front wall
FACE_U1 = FACE_U0 + FACE_T
FIT = 0.25                                 # sliding clearance, normal to the faces
# top rail (body, male dovetail on a plinth on the bar's shoulder)
PLINTH_V, PLINTH_U = 15.6, (-11.7, -1.0)
RAIL_C, NECK_HALF, HEAD_HALF = -6.5, 1.0, 3.6
RAIL_FLANK_V1, RAIL_TOP_V = 18.2, 18.65
RAIL_X1 = 23.0                             # rail, plinth and post end here; the bar is bare from here to the link end
SKIRT_X1 = 1.6                             # the lid grips the rail from X0 to here; from here on its edge is the latch tab
STOP_X0, STOP_H, STOP_GAP = 0.0, 1.4, 0.07  # the plinth steps up 1.4 at 45 deg here: the closing stop for the skirt's end (23 mm from the catch)
SKIRT_U = (-11.7, -1.25)
SKIRT_V0 = PLINTH_V + 0.3
# foot rail (body) and the lid's toe: one 45 deg flank, an outer curb
FOOT_Z0 = 1.7                              # floor of the channel the lid's foot runs in
RAIL2_U0, RAIL2_FLANK_U, RAIL2_TOP_U, RAIL2_TOP_Z = 22.4, 23.6, 25.8, 3.9
STEP_U, STEP_Z = 21.5, 2.0                 # low step that locates the board's lower edge (as v3's curb did)
CURB_U = (FACE_U1 + FIT, FACE_U1 + FIT + 1.25)
CURB_Z = 3.7
TOE_Z0 = FOOT_Z0 + FIT
TOE_U = RAIL2_FLANK_U + (TOE_Z0 - FOOT_Z0) + FIT * np.sqrt(2)
# latch: a tab in the roof's edge with a window that drops over a post at the end of the rail
TAB_U = (-11.7, -2.6)
TAB_SLIT = 0.8
TAB_X1 = 28.0
TAB_V0 = RAIL_TOP_V + 0.15                 # tab is 2.0 thick
POST_U = (-9.0, -5.0)
POST_X = (20.85, RAIL_X1)                  # full height; a 45 deg ramp leads up to it
POST_V1 = ROOF_V1
CATCH_GAP = 0.35                           # between the cross-bar and the post when the lid is against its stop
WIN_X, WIN_U = (18.3, RAIL_X1 + CATCH_GAP), (-9.4, -4.6)
BAR_X1 = RAIL_X1 + CATCH_GAP + 2.7
GUARD_X1, GUARD_V = 31.0, 18.6             # the plinth carries on under and past the tab's tip at this height, so nothing but a nail gets under it
SCOOP_X0, SCOOP_U, SCOOP_D = 26.6, (-10.6, -2.4), 1.7   # thumbnail scoop in it, under the tip
SEAT_GAP = 0.3                             # back-up 45 deg seat at the end wall stands off by this               # the tab's cross-bar: the catch
BAR_V0 = RAIL_TOP_V + 0.1                  # 18.75: catch is 2.05 deep
STOP_C = 1.5                               # 45 deg seat between the lid's -x end and the body's end wall
ENDWALL_U0 = -1.0
TEXT, PX, PY, DEBOSS = 'PARTY PRINT', 0.9, 1.0, 0.4
TEXT_XC, TEXT_U0 = 0.0, 9.5

# ---- link cable entry (as v3) -------------------------------------------------------------------------------
LINK_YR, LINK_Z, LINK_HOLE = 12.5, FLOOR + 2.4, 4.8
SILL_Z = Z_AX - PLUG_W / 2 - 0.45

uv = lambda y, z: (y - Y_AX, z - Z_AX)
vz = lambda z: z - Z_AX


def cable_path(apex_x=None, n=24):
    """Centre line of the USB-C cable, design frame, from the board plug's end to the battery plug's end.
    Returns (points Nx3, labels: index ranges of 'link loop' (outside), 'hood' (inside), 'top loop' (outside))."""
    R = BEND_R
    zc = Z_AX + DECK_V + CABLE_D / 2 + 0.15                       # lying on the deck
    A = np.array([BPLUG_X1, Y_AX + USB_YR, Z_AX])
    # 1. half turn at the link end, in a tilted plane, up into the hood
    dz = zc - A[2]
    dy = -np.sqrt((2 * R) ** 2 - dz ** 2)
    nrm = np.array([0, dy, dz]) / (2 * R)
    M = A + R * nrm
    t = np.linspace(0, np.pi, n)
    p1 = M[None] + R * (np.sin(t)[:, None] * np.array([1, 0, 0]) - np.cos(t)[:, None] * nrm)
    E = p1[-1]                                                     # heading -x at y = A.y + dy
    # 2. inside the hood: S-bend out to the far lane, hairpin, back along the near lane, quarter turn out over the bar
    u_ret = SKIRT_U[1] + CABLE_D / 2 + 0.75                        # near lane (next to the rail)
    u_out = u_ret + 2 * R                                          # far lane
    y_out, y_ret = Y_AX + u_out, Y_AX + u_ret
    sh = y_out - E[1]
    th = np.arccos(1 - sh / (2 * R))
    a = np.linspace(0, th, n // 2)
    s1 = np.c_[E[0] - R * np.sin(a), E[1] + R * (1 - np.cos(a)), np.full(len(a), zc)]
    s2c = np.array([s1[-1][0] - R * np.sin(th), s1[-1][1] - R * np.cos(th) + 0, zc])   # centre of the second arc
    s2c = np.array([s1[-1][0] - R * np.sin(th), y_out - R, zc])
    a2 = np.linspace(th, 0, n // 2)
    s2 = np.c_[s2c[0] - R * np.sin(a2) + 0 * a2, s2c[1] + R * np.cos(a2), np.full(len(a2), zc)]
    s2[:, 0] = s1[-1][0] - R * (np.sin(th) - np.sin(a2)) - 0      # x keeps decreasing
    s2[:, 0] = s1[-1][0] - (R * np.sin(th) - R * np.sin(a2))
    x_s = s2[-1][0]
    x_q = PORT_X - R                                               # quarter turn's centre: ends heading -y at PORT_X
    if apex_x is None:
        apex_x = x_s - 20.0
    h = np.linspace(np.pi / 2, 3 * np.pi / 2, n)                   # hairpin, centre (apex_x, (y_out + y_ret) / 2)
    hp = np.c_[apex_x + R * np.cos(h) * 1.0, (y_out + y_ret) / 2 + R * np.sin(h), np.full(n, zc)]
    hp[:, 0] = apex_x - R * np.sin(h - np.pi / 2)
    q = np.linspace(0, np.pi / 2, n // 2)
    qt = np.c_[x_q + R * np.sin(q), y_ret - R * (1 - np.cos(q)), np.full(len(q), zc)]
    # 3. outside: up the console over the battery's plug, round, and down into it
    F = np.array([PORT_X, Y_AX - BATTERY_D / 2 - (PLUG_L - PLUG_TIP), Z_AX])     # end of the battery plug's body
    c = np.linspace(0, np.pi, n)
    loop = np.c_[np.full(n, PORT_X), F[1] - R * np.sin(c), F[2] + R + R * np.cos(c)]
    pts = [p1, s1[1:], s2[1:], np.array([[apex_x, y_out, zc]]), hp[1:], np.array([[x_q, y_ret, zc]]), qt[1:], loop]
    out = np.vstack(pts)
    i1 = len(p1)
    i2 = len(out) - len(loop)
    return out, {'link loop (outside)': (0, i1), 'in the hood': (i1 - 1, i2), 'top loop (outside)': (i2 - 1, len(out))}


def path_len(p):
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def fitted_cable():
    """Hairpin position so that the flexible length is CABLE_L - 2 PLUG_L."""
    want = CABLE_L - 2 * PLUG_L
    lo, hi = -60.0, 30.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if path_len(cable_path(mid)[0]) > want:
            lo = mid
        else:
            hi = mid
    return cable_path((lo + hi) / 2), (lo + hi) / 2


if __name__ == '__main__':
    (p, lab), ax = fitted_cable()
    print('XE', XE, 'BAT', BAT_X0, BAT_X1, 'PORT_X', PORT_X, 'LIP_X0', LIP_X0, 'pack', XE - X0, 'BPLUG', BPLUG_X0, BPLUG_X1)
    print('hairpin apex x', ax, 'total', path_len(p))
    for k, (i, j) in lab.items():
        print(k, round(path_len(p[i:j]), 1), p[i:j].min(0).round(1), p[i:j].max(0).round(1))
    d = np.linalg.norm(np.diff(p, axis=0), axis=1)
    print('max step', d.max(), 'min', d.min())
