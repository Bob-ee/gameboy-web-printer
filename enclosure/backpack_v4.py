"""Backpack v4: build123d model. Run:  DO_NOT_TRACK=1 cad run backpack_v4.py     (from enclosure/)

Parts (real B-rep, right-handed: cad = (x, -y, z) of the design frame in backpack_v4_params.py):
  body    bar with the battery bore (now loaded from the power-switch end; a fixed 45 deg lip at the link end),
          board pocket, a bayonet collar for the end cover, two dovetail rails for the lid, a latch post.
          The scan-contoured underside is NOT in this B-rep: the body is modelled down to z = -8 and
          backpack_v4_check.py cuts it with the height-map solid K from backpack_v3.py (mesh boolean).
  lid     the "hood": roof + front wall, slides on along x from the power-switch end, held by the two dovetails,
          stopped by a 45 deg seat on the body's end wall, locked by a tab whose window drops over the post.
  cover   bayonet end cover A / B / C (slab thickness), two ears, two in-plane latch arms.
Check:  cad stl dfm stl/backpack4-*-print.stl --process printing --technology fdm --material petg
"""
import math
from pathlib import Path

import build123d as bd
from cad import model

import backpack_v4_params as P
from backpack_v4_params import *   # noqa: F401,F403  (numbers only)

HERE = Path(__file__).resolve().parent
COL = {'body': '#f2b632', 'lid': '#d9532b', 'cover': '#3b7dd8', 'battery': '#2b2b2b', 'board': '#1f6b3a',
       'plug': '#111111', 'cable': '#222222', 'console': '#8a6fb0'}


# ---- helpers (kernel objects are only made inside model bodies) -----------------------------------------------
def W(x, u, v):
    return (x, -(Y_AX + u), Z_AX + v)


def prism(pts, x0, x1):
    """Section polygon in (u, v) extruded from x0 to x1."""
    wire = bd.Polyline(*[W(x0, u, v) for u, v in pts], close=True)
    return bd.Solid.extrude(bd.Face(wire), bd.Vector(x1 - x0, 0, 0))


def box(u0, v0, u1, v1, x0, x1):
    return prism([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], x0, x1)


def prism_u(pts_xv, u0, u1):
    wire = bd.Polyline(*[W(x, u0, v) for x, v in pts_xv], close=True)
    return bd.Solid.extrude(bd.Face(wire), bd.Vector(0, -(u1 - u0), 0))


def prism_v(pts_xu, v0, v1):
    wire = bd.Polyline(*[W(x, u, v0) for x, u in pts_xu], close=True)
    return bd.Solid.extrude(bd.Face(wire), bd.Vector(0, 0, v1 - v0))


def cyl(r, x0, x1):
    return bd.Pos((x0 + x1) / 2, -Y_AX, Z_AX) * bd.Rot(0, 90, 0) * bd.Cylinder(r, x1 - x0)


def cone(r0, r1, x0, x1):
    return bd.Pos((x0 + x1) / 2, -Y_AX, Z_AX) * bd.Rot(0, 90, 0) * bd.Cone(r0, r1, x1 - x0)


def pie(a0, a1, x0, x1, r=40.0):
    n = max(2, int(abs(a1 - a0) / 5) + 1)
    pts = [(0.0, 0.0)] + [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return prism(pts, x0, x1)


def fuse(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def rail_pts(grow=0.0, v_bot=None):
    """Top rail section (male dovetail). grow > 0 gives the lid's groove (offset by `grow` normal to the faces)."""
    g = grow * math.sqrt(2)
    v0 = PLINTH_V if v_bot is None else v_bot
    run = RAIL_FLANK_V1 - PLINTH_V                      # 45 deg flank: 2.6 out for 2.6 up
    ur = lambda v: RAIL_C + NECK_HALF + g + (v - PLINTH_V)
    vt = PLINTH_V + (HEAD_HALF + grow - NECK_HALF - g)  # where the flank meets the head's side
    top = RAIL_TOP_V + grow
    assert abs(NECK_HALF + run - HEAD_HALF) < 1e-9
    return [(ur(v0), v0), (RAIL_C + HEAD_HALF + grow, vt), (RAIL_C + HEAD_HALF + grow, top),
            (RAIL_C - HEAD_HALF - grow, top), (RAIL_C - HEAD_HALF - grow, vt), (2 * RAIL_C - ur(v0), v0)]


FOOT_PTS = [(STEP_U, ZB), (STEP_U, vz(STEP_Z)), (RAIL2_U0, vz(STEP_Z)), (RAIL2_U0, vz(RAIL2_TOP_Z)), (RAIL2_TOP_U, vz(RAIL2_TOP_Z)),
            (RAIL2_FLANK_U, vz(FOOT_Z0)), (CURB_U[0], vz(FOOT_Z0)), (CURB_U[0], vz(CURB_Z)), (CURB_U[1] - 0.6, vz(CURB_Z)),
            (CURB_U[1], vz(CURB_Z) - 0.6), (CURB_U[1], ZB)]


# ---- body -----------------------------------------------------------------------------------------------------
def body_shape():
    seat_x1 = X_LEG1
    # prismatic part (everything but the tube), then the pin-channel void between the pin rows, then the tube
    mass = fuse([
        box(-R_OUT, ZB, YR_PIN, 1.0, X0, XE),                                                  # under and beside the bar
        box(YR_PIN - 0.01, ZB, STEP_U + 0.01, vz(FLOOR), X0, XE),                              # floor under the board
        prism(FOOT_PTS, X0, XE),                                                               # step, foot rail, channel, curb
        prism([(ENDWALL_U0, 5.0), (ENDWALL_U0, DECK_V), (16.5, DECK_V), (16.5, DECK_V - 1.0), (YR_PIN, DECK_V - 1.0),
               (YR_PIN, PIN_CH), (0.0, PIN_CH), (0.0, 5.0)], X0, XE),                          # deck over the bar + shelf over the top pin row
        prism([(PLINTH_U[0], 5.0), (PLINTH_U[0], PLINTH_V), (PLINTH_U[1], PLINTH_V), (PLINTH_U[1], 5.0)], X0, GUARD_X1),   # plinth (runs on under and past the tab's tip)
        prism(rail_pts(v_bot=PLINTH_V - 0.2), X0, GUARD_X1),                                   # top rail
        prism_u([(STOP_X0, PLINTH_V - 0.1), (STOP_X0 + STOP_H + 0.1, PLINTH_V + STOP_H), (GUARD_X1, PLINTH_V + STOP_H), (GUARD_X1, PLINTH_V - 0.1)],
                PLINTH_U[0], PLINTH_U[1]),                                                     # closing stop: the plinth steps up at 45 deg
    ])
    mass = mass - prism_u([(SCOOP_X0, RAIL_TOP_V + 0.1), (SCOOP_X0 + SCOOP_D + 0.1, RAIL_TOP_V - SCOOP_D), (GUARD_X1 + 1, RAIL_TOP_V - SCOOP_D), (GUARD_X1 + 1, RAIL_TOP_V + 0.1)],
                          SCOOP_U[0], SCOOP_U[1])                                              # thumbnail scoop (45 deg at the end that prints first)
    mass = mass - box(0.0, -PIN_CH, YR_PIN + 0.01, PIN_CH, PK_X0, XE + 1)                      # void between the pin rows
    # end wall at the power-switch end: closes the pocket and the cable space; the lid's roof and front wall slide past its edges
    ew_top = ROOF_V0 - 0.2
    ew = prism([(ENDWALL_U0, 0.0), (ENDWALL_U0, ew_top), (FACE_U0 - 0.2, ew_top), (FACE_U0 - 0.2, vz(RAIL2_TOP_Z) - 0.1),
                (STEP_U, vz(RAIL2_TOP_Z) - 0.1), (STEP_U, vz(FLOOR) - 0.2), (0.0, vz(FLOOR) - 0.2), (0.0, 0.0)], X0, PK_X0)
    ew = ew - prism_u([(X0 - 0.1, ew_top - STOP_C - 0.1), (X0 - 0.1, ew_top + 0.1), (X0 + STOP_C + 0.1, ew_top + 0.1)], ENDWALL_U0 - 1, FACE_U0 + 1)   # 45 deg seat, top edge
    fu = FACE_U0 - 0.2
    ew = ew - prism_v([(X0 - 0.1, fu - STOP_C - 0.1), (X0 - 0.1, fu + 0.1), (X0 + STOP_C + 0.1, fu + 0.1)], vz(RAIL2_TOP_Z) - 0.2, ew_top + 1)       # 45 deg seat, front edge
    # latch post on the end of the top rail, with a 45 deg ramp in front of it (prints without support, lifts the tab on closing)
    rise = POST_V1 - RAIL_TOP_V
    post = prism_u([(POST_X[0] - rise, RAIL_TOP_V - 0.1), (POST_X[0], POST_V1), (POST_X[1], POST_V1), (POST_X[1], RAIL_TOP_V - 0.1)], POST_U[0], POST_U[1])
    # collar for the end cover: only where it does not meet the board's pins
    col = cyl(R_COLLAR, X0, X_COLLAR1) + cone(R_COLLAR, R_OUT, X_COLLAR1, X_COLLAR1 + (R_COLLAR - R_OUT))
    col = col & (box(-30, -30, YR_PIN, 30, X0 - 1, X0 + 20) + box(YR_PIN - 0.01, -9.3, 30, 9.3, X0 - 1, X0 + 20))
    # no sill at the link end (v3 had one): the board, wires soldered on, slides into its pocket from this end, pins in their channels
    body = fuse([mass, ew, post, col, cyl(R_OUT, X0, XE)])
    # ---- cuts
    r_e = R_BORE + BORE_EASE / 2
    cuts = [cyl(R_BORE, X0 - 1, BAT_X1 - GRIP),                                                # grip bore
            cyl(r_e, BAT_X0 + GRIP, BAT_X1 - 2.5 * GRIP), cyl(r_e, BAT_X1 - 1.5 * GRIP, LIP_X0),   # relieved between the two grip bands
            cone(r_e, LIP_R, LIP_X0, XE), cyl(LIP_R, XE, XE + 1),                        # fixed 45 deg lip for the battery's tapered top
            cyl(R_SEAT, X0 - 1, seat_x1),                                                      # where the cover sits
            box(-30, -WIN_HALF, -2.0, WIN_HALF, WIN_X0, XE + 1)]                               # slot for the battery's USB plug, open at the link end
    for k in (0, 180):
        c, l = PHI_CHAN + k, PHI_LOCK + k
        cuts.append(cyl(R_GROOVE, X0 - 1, seat_x1) & pie(c - CHAN_HALF, c + CHAN_HALF, X0 - 1, seat_x1))            # entry channel
        cuts.append(cyl(R_GROOVE, X0 + LEDGE, seat_x1) & pie(l - CHAN_HALF, c + CHAN_HALF, X0 + LEDGE, seat_x1))    # leg: the ear turns under... over the ledge
        cuts.append(cone(R_GROOVE, R_SEAT, seat_x1 - 0.01, seat_x1 + (R_GROOVE - R_SEAT)) &
                    pie(l - CHAN_HALF, c + CHAN_HALF, seat_x1 - 0.02, seat_x1 + 3))                                  # 45 deg ceiling
        t0 = c + (PHI_CHAN - PHI_LOCK) - (TOOTH_TH[0] + TOOTH_TH[1]) / 2 + TOOTH_TH[0]                               # where a latch tooth meets the bed end on the way in
        cuts.append(cone(R_SEAT + 1.9, R_SEAT, X0 - 0.01, X0 + 1.9) & pie(t0 - 3, t0 + (TOOTH_TH[1] - TOOTH_TH[0]) + 3, X0 - 1, X0 + 3))   # lead-in for the tooth
    body = body - fuse(cuts)
    body.label = 'body'
    body.color = COL['body']
    return body


@model
def body():
    return body_shape()


# ---- lid ------------------------------------------------------------------------------------------------------
FONT = {'P': '11110 10001 10001 11110 10000 10000 10000', 'A': '01110 10001 10001 11111 10001 10001 10001',
        'R': '11110 10001 10001 11110 10100 10010 10001', 'T': '11111 00100 00100 00100 00100 00100 00100',
        'Y': '10001 10001 01010 00100 00100 00100 00100', 'I': '01110 00100 00100 00100 00100 00100 01110',
        'N': '10001 11001 10101 10011 10001 10001 10001', ' ': ' '.join(['00000'] * 7)}


def text_runs():
    """Debossed mark as horizontal runs of pixels: (x0, x1, u0, u1). Reads left to right from the back, top towards the console's top."""
    w = len(TEXT) * 6 - 1
    runs = []
    for n, ch in enumerate(TEXT):
        for r, row in enumerate(FONT[ch].split()):
            c = 0
            while c < 5:
                if row[c] == '1':
                    c1 = c
                    while c1 < 5 and row[c1] == '1':
                        c1 += 1
                    x = TEXT_XC - w * PX / 2 + (n * 6 + c) * PX
                    runs.append((x - 0.01, x + (c1 - c) * PX + 0.01, TEXT_U0 + r * PY - 0.01, TEXT_U0 + (r + 1) * PY + 0.01))
                    c = c1
                else:
                    c += 1
    return runs


def lid_shape():
    ch = 1.2                                                                                   # 45 deg on the two long edges that lie on the bed
    shell = prism([(SKIRT_U[0], ROOF_V0), (SKIRT_U[0], ROOF_V1 - ch), (SKIRT_U[0] + ch, ROOF_V1), (FACE_U1 - ch, ROOF_V1), (FACE_U1, ROOF_V1 - ch),
                   (FACE_U1, vz(TOE_Z0)), (TOE_U, vz(TOE_Z0)), (FACE_U0, vz(TOE_Z0) + (FACE_U0 - TOE_U)), (FACE_U0, ROOF_V0)], X0, XE)
    skirt = box(SKIRT_U[0], SKIRT_V0, SKIRT_U[1], ROOF_V0 + 0.01, X0, SKIRT_X1) - prism(rail_pts(grow=FIT, v_bot=PLINTH_V - 0.5), X0 - 1, SKIRT_X1 + 1)
    tab_thick = box(TAB_U[0], TAB_V0, TAB_U[1], ROOF_V0 + 0.01, SKIRT_X1, TAB_X1)             # tab is 2.0 thick (the roof is 1.6)
    bar = box(TAB_U[0], BAR_V0, TAB_U[1], ROOF_V0 + 0.01, WIN_X[1], BAR_X1)                   # the catch
    ew_top, fu = ROOF_V0 - 0.2, FACE_U0 - 0.2
    g = SEAT_GAP
    seat_roof = prism_u([(X0, ew_top - STOP_C + g), (X0, ROOF_V0 + 0.01), (X0 + STOP_C + 0.2 - g, ROOF_V0 + 0.01)], ENDWALL_U0 + 0.3, FACE_U0 + 0.01)
    seat_face = prism_v([(X0, fu - STOP_C + g), (X0, FACE_U0 + 0.01), (X0 + STOP_C + 0.2 - g, FACE_U0 + 0.01)], vz(RAIL2_TOP_Z) + 0.3, ROOF_V0 + 0.01)
    skirt = skirt - prism_u([(STOP_X0 + STOP_GAP - 1.0, PLINTH_V - 1.0), (SKIRT_X1 + 1.0, PLINTH_V + SKIRT_X1 + 1.0 - STOP_X0 - STOP_GAP), (SKIRT_X1 + 1.0, PLINTH_V - 1.0)],
                            SKIRT_U[0] - 1, SKIRT_U[1] + 1)                                    # its end is cut at 45 deg to sit on the body's stop
    lid = fuse([shell, skirt, tab_thick, bar, seat_roof, seat_face])
    cuts = [box(TAB_U[1], ROOF_V0 - 1, TAB_U[1] + TAB_SLIT, ROOF_V1 + 1, SKIRT_X1, XE + 1),                           # slit beside the tab
            box(SKIRT_U[0] - 1, TAB_V0 - 3, TAB_U[1] + TAB_SLIT, ROOF_V1 + 1, TAB_X1, XE + 1),                        # no roof edge past the tab: finger room, cable exit
            box(WIN_U[0], TAB_V0 - 1, WIN_U[1], ROOF_V1 + 1, WIN_X[0], WIN_X[1])]                                     # window for the post
    for sg in (-1, 1):                                                                                                # BOOT / EN
        cuts.append(box(FACE_U0 - 1, sg * BTN_OFF - BTN_HOLE[1] / 2, FACE_U1 + 1, sg * BTN_OFF + BTN_HOLE[1] / 2, BTN_X - BTN_HOLE[0] / 2, BTN_X + BTN_HOLE[0] / 2))
    for k in range(LED_SLOTS):                                                                                        # light grille
        x = LED_X + (k - (LED_SLOTS - 1) / 2) * LED_PITCH
        cuts.append(box(FACE_U0 - 1, -LED_SLOT[1] / 2, FACE_U1 + 1, LED_SLOT[1] / 2, x - LED_SLOT[0] / 2, x + LED_SLOT[0] / 2))
    for x0, x1, u0, u1 in text_runs():
        cuts.append(box(u0, ROOF_V1 - DEBOSS, u1, ROOF_V1 + 1, x0, x1))
    lid = lid - fuse(cuts)
    lid.label = 'lid'
    lid.color = COL['lid']
    return lid


@model
def lid():
    return lid_shape()


# ---- end cover (its own frame: disc in XY, z = 0 inner face on the bed, z = T outer face) -----------------------
def lpie(a0, a1, h, r=30.0):
    n = max(2, int(abs(a1 - a0) / 5) + 1)
    pts = [(0.0, 0.0)] + [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return bd.Solid.extrude(bd.Face(bd.Polyline(*[(x, y, -1.0) for x, y in pts], close=True)), bd.Vector(0, 0, h + 2))


def lcyl(r, z0, z1):
    return bd.Pos(0, 0, (z0 + z1) / 2) * bd.Cylinder(r, z1 - z0)


def cover_shape(size):
    T = COVER_T[size]
    parts, cuts = [lcyl(R_COVER, 0, T)], []
    for k in (0, 180):
        parts.append(lcyl(R_EAR, 0, T) & lpie(k - EAR_HALF, k + EAR_HALF, T))                                        # ear
        free = (lcyl(ARM_R[0], -1, T + 1) - lcyl(SLIT_R0, -1, T + 1)) & lpie(k + EAR_HALF + 1, k + ARM_TH1, T)
        free = free + ((lcyl(30, -1, T + 1) - lcyl(SLIT_R0, -1, T + 1)) & lpie(k + EAR_HALF + 1, k + TOOTH_TH[0], T))
        tooth = (lcyl(R_EAR, 0, T) - lcyl(TOOTH_R0, -1, T + 1)) & lpie(k + TOOTH_TH[0], k + TOOTH_TH[1], T)
        nub = (lcyl(R_COVER - 0.3, T - 0.01, T + NUB_H) - lcyl(TOOTH_R0, -1, T + NUB_H + 1)) & lpie(k + TOOTH_TH[0] + 3, k + TOOTH_TH[1] - 3, T + NUB_H)
        cuts.append(free - tooth)
        parts += [tooth, nub]
    c = fuse(parts[:3]) - fuse(cuts)
    c = fuse([c] + parts[3:])
    for i in range('ABC'.index(size) + 1):                                                                           # 1 / 2 / 3 dimples
        c = c - (bd.Pos((i - 'ABC'.index(size) / 2) * 3.0, 0, T - 0.6) * bd.Cylinder(0.9, 2.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
    c.label = 'cover-' + size
    c.color = COL['cover']
    return c


def place_cover(shape, size, phi0=PHI_LOCK, dx=0.0):
    a = math.radians(phi0)
    pl = bd.Plane(origin=(X0 + LEDGE + COVER_T[size] + dx, -Y_AX, Z_AX), x_dir=(0, -math.cos(a), math.sin(a)), z_dir=(-1, 0, 0))
    return pl.location * shape


@model
def cover_a():
    return cover_shape('A')


@model
def cover_b():
    return cover_shape('B')


@model
def cover_c():
    return cover_shape('C')


# ---- stand-ins --------------------------------------------------------------------------------------------------
def battery_shape():
    b = cyl(BATTERY_D / 2, BAT_X0, BAT_X1 - TAPER_L) + cone(BATTERY_D / 2, TOP_D / 2, BAT_X1 - TAPER_L, BAT_X1)
    b.label, b.color = 'battery', COL['battery']
    return b


def board_shape():
    pcb0 = YR_PIN + PIN_LEN
    top = YR_PIN + BOARD_H
    b = fuse([box(pcb0, -BOARD_W / 2, pcb0 + 1.6, BOARD_W / 2, BX0, BX1),
              box(YR_PIN, PIN_ROW_IN, pcb0 + 0.1, PIN_ROW_OUT, BX0 + 1, BX1 - 1), box(YR_PIN, -PIN_ROW_OUT, pcb0 + 0.1, -PIN_ROW_IN, BX0 + 1, BX1 - 1),
              box(pcb0 + 1.5, -10.5, top, 10.5, BX0, BX1),
              box(pcb0 + 1.5, -BOARD_W / 2, pcb0 + 2.8, BOARD_W / 2, BX0, BX1),
              box(USB_YR - 1.6, -4.5, USB_YR + 1.6, 4.5, BX1 - 6, BX1 + USB_OVERHANG)])
    b.label, b.color = 'board', COL['board']
    return b


def plugs_shape():
    bp = box(USB_YR - PLUG_T / 2, -PLUG_W / 2, USB_YR + PLUG_T / 2, PLUG_W / 2, BPLUG_X0, BPLUG_X1)
    u0 = -BATTERY_D / 2
    ap = box(u0 - (PLUG_L - PLUG_TIP), -PLUG_W / 2, u0 + 0.2, PLUG_W / 2, PORT_X - PLUG_T / 2, PORT_X + PLUG_T / 2)
    bp.label, ap.label = 'board_plug', 'battery_plug'
    bp.color = ap.color = COL['plug']
    return bp, ap


def cable_shape():
    (pts, _), _ = P.fitted_cable()
    w = [bd.Vector(x, -y, z) for x, y, z in pts]
    path = bd.Polyline(*w)
    t = path % 0
    prof = bd.Plane(origin=w[0], z_dir=t) * bd.Circle(CABLE_D / 2)
    c = bd.sweep(prof, path=path, transition=bd.Transition.ROUND)
    c.label, c.color = 'cable', COL['cable']
    return c


def console_shape():
    """Crude stand-in for pictures only (the checks use the scan): shell, cartridge shelf, AA hump."""
    zb = -VELCRO
    sh = bd.Pos(0, -66.75, zb - 13.5) * bd.Box(77.9, 133.5, 27.0)
    sh = sh - (bd.Pos(0, -12.0, zb - 4.3 + 5) * bd.Box(77.9 + 1, 24.0, 8.6 + 10))             # recessed shelf round the cartridge slot
    cart = bd.Pos(0, -10.0, zb - 8.6 + 1.0) * bd.Box(57.0, 32.0, 7.0)                         # a cartridge in the slot
    hump = bd.Pos(0, -98.0, zb + 2.0) * bd.Box(62.0, 50.0, 4.0)
    c = sh + cart + hump
    c.label, c.color = 'console', COL['console']
    return c


def scene(lid_dx=0.0, with_lid=True, with_cover=True, cover_phi=PHI_LOCK, cover_dx=0.0, explode=0.0):
    b = body().shape - (bd.Pos(0, -50, -4 - 3.4) * bd.Box(120, 80, 8)) - (bd.Pos(0, -50, -4) * bd.Box(64, 80, 8))   # pictures only: stand-in for the scan cut
    b.label = 'body'
    kids = [b]
    if with_lid:
        l = bd.Pos(lid_dx, 0, explode) * lid().shape
        l.label = 'lid'
        kids.append(l)
    if with_cover:
        c = place_cover(cover_b().shape, 'B', cover_phi, cover_dx)
        c.label = 'cover'
        kids.append(c)
    kids += [battery_shape(), board_shape(), *plugs_shape(), cable_shape(), console_shape()]
    return bd.Compound(children=kids, label='backpack4')


@model
def assembly():
    return scene()


@model
def assembly_open():
    return scene(with_lid=False)


@model
def assembly_sliding():
    return scene(lid_dx=-45.0, cover_phi=PHI_CHAN, cover_dx=-9.0)


if __name__ == '__main__':
    import sys
    out = HERE / 'stl'
    which = sys.argv[1:] or ['parts']
    if 'parts' in which:
        for nm, m in (('body-brep', body), ('lid', lid), ('cover-A', cover_a), ('cover-B', cover_b), ('cover-C', cover_c)):
            h = m()
            h.export(str(out / f'backpack4-{nm}.step'), str(out / f'backpack4-{nm}-design.stl'))
    if 'asm' in which:
        assembly()
        assembly_open()
        assembly_sliding()
