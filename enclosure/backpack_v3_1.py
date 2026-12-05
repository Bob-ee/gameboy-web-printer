"""Backpack v3.1: new lid + battery end plug for the body that is ALREADY PRINTED (stl/backpack3-body-printed.stl).
Run: .venv/bin/python enclosure/backpack_v3_1.py        (NOIMG=1 skips the pictures)

The body is not changed. backpack_v3.py is not changed either; this file imports it, rebuilds its body, proves that it
is the printed one, and builds two new parts against it:

  lid   as v3 (same outside, same foot ridge in the curb's groove, same drop-on-and-slide-2-mm path) but
        - its closed +x end wall is gone (the plug closes that end now),
        - it has a real latch: a tongue cut out of the roof at the link-port end (4.5 wide, 10.9 long, runs down the
          console, so it prints flat with its layers along its length) with a 1.35 mm saw tooth under it and a
          thumbnail notch in the roof's edge in front of it.
  plug  goes into the open end of the battery bore after the battery: a disc in the bore mouth in front of the
        battery's top end (the battery cannot slide out), a tapered collar round the battery's narrow top (3 sizes),
        and, reaching out through the open end of the plug slot, the wall that closes the pocket's end plus a block
        under the roof with the pocket for the lid's tooth. Lid and plug lock each other: the tooth holds the plug in
        the bore, the plug (held by the bore in every direction but out) stops the lid sliding back down the console.

WHY THIS AND NOT HOOKS ON THE BODY: to come off, the lid must first move 1.4 mm down the console (+y). Stopping that
needs a surface on the body that faces up the console (-y). The printed body has none that a lid can reach except
the 0.55 mm 45 deg bead (see check 'body faces'), so the catch surface is brought in by the plug.
HONEST LIMIT: the positive lock is at the link-port end only. The power-switch end is held as before (ridge in groove,
bead), now with the other end pinned.
"""
import os, sys, json
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backpack_v3 as v3
from backpack_v3 import (prism_x, prism_y, extrude, box3, union, cut, overlap, pieces, tube, rbox, A, big, to_bed, from_bed,
                         to_manifold, Y_AX, Z_AX, X0, XE, PK_X0, PK_X1, R_OUT, BAT_X0, BAT_X1, BATTERY_D, PORT_X, SOCK_X0, FIN_X0,
                         YR_LID, YR_FACE, YR_SEAM, ZR_TOP, POCKET_W, FIT, LID_TRAVEL, R_LID, R_BODY, OUT)

# ---- battery top end (owner's description, NOT measured: see BACKPACK_V3.md "measure") ---------------------------------
TAPER_L = 9.5                                       # the top end is narrower and reaches full diameter this far down
TOP_D = {'A': 20.0, 'B': 21.5, 'C': 23.0}           # collar sizes: diameter of the battery's very top that each one takes
COLLAR_GAP = 0.25                                   # air between collar and the assumed taper
COLLAR_L, COLLAR_MIN = 6.0, 0.6                     # collar no longer than this; stops where its wall would be thinner than this
# ---- plug ---------------------------------------------------------------------------------------------------------------
R_MOUTH = v3.R_BORE + v3.BORE_EASE / 2              # 12.6: the bore from the second grip band to the open end
PLUG_R = 12.45                                      # disc and collar outside radius (0.15 under the modelled bore)
DISC_X0 = BAT_X1 + 0.3                              # inner face of the disc: 0.1..0.3 in front of the battery (it has 0.2 end play)
PLUG_X1 = XE - 0.02                                 # flush with the end of the pack: nothing sticks out
PULL_D = 9.0                                        # hole in the disc: hook a nail in it to pull the plug
NECK_X0 = XE - 1.4                                  # bridge through the open end of the plug slot: only the last 1.4 mm of the slot ...
NECK_ZR = (4.3, 6.55)                               # ... and only its outer 2.25 mm: clear of the USB plug whichever way round the port is
USB_NOTCH = 6.9                                     # collar: open this far either side of the port (the whole slot)
USB_NOTCH_END = 4.25                                # disc: only +-4.25 (a plug lying along the battery is 8 wide and passes the end; one across it ends at x 39.25)
WALL_X0 = XE - 1.6                                  # pocket end wall (was the lid's "end strip")
BLOCK_X0, BLOCK_YR, BLOCK_ZR = 30.5, (10.3, 15.0), (9.9, 13.05)   # block under the roof with the latch pocket
# ---- latch ----------------------------------------------------------------------------------------------------------------
TAB_X, TAB_YR = (33.5, 38.0), (10.6, 21.5)         # tongue in the roof; root at yr 21.5, free end towards the bar
TAB_SLOT, TAB_T = 0.5, 1.3                          # slot either side; tongue thickness (roof is 1.6: 0.3 recessed on top)
NOTCH_YR0 = YR_SEAM - 0.1                           # thumbnail notch: from the roof's edge to the tongue's tip, through the roof
TOOTH_H = 1.35                                      # below the roof's underside
CATCH_YR, UNDERCUT = 12.50, 8.0                     # catch face (at the roof's underside) and its lean, degrees: pulling draws the tooth DOWN
RAMP_YR = 11.2                                      # the tooth's lead-in ramp starts here
POCKET_DEPTH, CATCH_GAP = 1.4, 0.10                 # pocket in the block; air between the two catch faces
GUSSET_YR = 21.8                                    # buttress behind the block, 45 deg, from the block's back face out to here along the end wall
POCKET_X = (TAB_X[0] - 0.05, TAB_X[1] + 0.05)       # tooth is 0.1 narrower than the tongue each side -> 0.15 per side in x
E_PETG, MU = 2000.0, (0.2, 0.4)

_zr = v3._zr                                         # 13.25 underside of the roof
tan_u = np.tan(np.radians(UNDERCUT))
TOOTH = Polygon([A(RAMP_YR, _zr + 0.2), A(CATCH_YR, _zr + 0.2), A(CATCH_YR, _zr), A(CATCH_YR + TOOTH_H * tan_u, _zr - TOOTH_H),
                 A(CATCH_YR + TOOTH_H * tan_u - 0.3, _zr - TOOTH_H), A(RAMP_YR, _zr)])
_pw = CATCH_YR + CATCH_GAP + (_zr - BLOCK_ZR[1]) * tan_u                                # pocket's catch wall at the top of the block
POCKET = Polygon([A(BLOCK_YR[0] - 0.2, BLOCK_ZR[1] - POCKET_DEPTH), A(_pw + POCKET_DEPTH * tan_u, BLOCK_ZR[1] - POCKET_DEPTH),
                  A(_pw, BLOCK_ZR[1]), A(_pw, BLOCK_ZR[1] + 0.3), A(BLOCK_YR[0] - 0.2, BLOCK_ZR[1] + 0.3)])


def build_lid(K, outer=None, tooth=True, bead=True, extra_cuts=(), extra_parts=()):   # the last three are for v3.2; defaults = v3.1
    """v3's lid (copied from backpack_v3.build, same order) minus the end strip, plus the latch."""
    outer = outer or v3.outer_solid()
    lx0 = PK_X0 + 0.2
    shell = trimesh.boolean.intersection([outer, prism_x(v3.LREG, lx0, XE + 1)], engine='manifold')
    stop = prism_y(Polygon([(PK_X1, Z_AX + POCKET_W / 2 + 0.1), (PK_X1, Z_AX + POCKET_W / 2 - 1.75), (PK_X1 + 1.85, Z_AX + POCKET_W / 2 + 0.1)]),
                   Y_AX + 16.5, Y_AX + YR_LID + 0.1)
    yp = Y_AX + YR_LID
    pads = [extrude(Polygon([(x0, yp + 0.1), (x1 + v3.LID_PAD + 0.1, yp + 0.1), (x1, yp - v3.LID_PAD), (x0, yp - v3.LID_PAD)]), 2 * h, Z_AX - h)
            for x0, x1, h in ((PK_X1 - 16.0, PK_X1 - 5.0, 4.0), (PK_X0 + 6.5, PK_X0 + 9.5, 9.0))]
    lid = union([shell, v3.fin_solid(), stop, prism_x(v3.LID_FILL, lx0, XE - 0.5), prism_x(v3.HRIDGE, lx0 + 0.3, v3.HINGE_X[1])] + pads)
    zt = Z_AX + ZR_TOP
    lcuts = [K] + list(extra_cuts)
    if bead:
        lcuts.append(prism_x(v3.BUMP.buffer(v3.SEAT, join_style=2), v3.BEAD_X[0] - 0.25, v3.BEAD_X[1] + 0.25))   # groove for the body's bead (still there in v3.1)
    lcuts += [
             box3(SOCK_X0, Y_AX + YR_LID - 1.0, -9, XE + 1, Y_AX + v3.YR_SOCK_END, Z_AX + v3.SOCK_ZR[1]),
             v3.text_solid(zt - v3.DEBOSS, zt + 1),
             # latch: two slots, the thumbnail notch in front of the tongue, and the tongue thinned from the top
             box3(TAB_X[0] - TAB_SLOT, Y_AX + TAB_YR[0], Z_AX + _zr - 1, TAB_X[0], Y_AX + TAB_YR[1], zt + 1),
             box3(TAB_X[1], Y_AX + TAB_YR[0], Z_AX + _zr - 1, TAB_X[1] + TAB_SLOT, Y_AX + TAB_YR[1], zt + 1),
             box3(TAB_X[0] - TAB_SLOT, Y_AX + NOTCH_YR0 - 1, Z_AX + _zr - 1, TAB_X[1] + TAB_SLOT, Y_AX + TAB_YR[0], zt + 1),
             box3(TAB_X[0] - 0.01, Y_AX + TAB_YR[0] - 0.01, Z_AX + _zr + TAB_T, TAB_X[1] + 0.01, Y_AX + TAB_YR[1], zt + 1)]
    fill = prism_x(v3.FIN_FILL, SOCK_X0 - 0.1, XE - 0.5)
    for sg in (-1, 1):
        lcuts.append(box3(v3.BTN_X - v3.BTN_HOLE[0] / 2, Y_AX + YR_LID - 1, Z_AX + sg * v3.BTN_OFF - v3.BTN_HOLE[1] / 2,
                          v3.BTN_X + v3.BTN_HOLE[0] / 2, Y_AX + YR_FACE + 1, Z_AX + sg * v3.BTN_OFF + v3.BTN_HOLE[1] / 2))
    for k in range(v3.LED_SLOTS):
        x = v3.LED_X + (k - (v3.LED_SLOTS - 1) / 2) * v3.LED_PITCH
        lcuts.append(box3(x - v3.LED_SLOT[0] / 2, Y_AX + YR_LID - 1, Z_AX - v3.LED_SLOT[1] / 2, x + v3.LED_SLOT[0] / 2, Y_AX + YR_FACE + 1, Z_AX + v3.LED_SLOT[1] / 2))
    parts = [cut(lid, lcuts), fill] + (list(extra_parts) if tooth else [])
    if tooth:
        parts.append(prism_x(TOOTH, TAB_X[0] + 0.1, TAB_X[1] - 0.1))
    return union(parts)


def battery_radius(x, top_d):
    """ASSUMED battery outline near its top end: straight taper from top_d at the top to full diameter TAPER_L down."""
    return np.minimum(BATTERY_D / 2, top_d / 2 + (BATTERY_D / 2 - top_d / 2) * (BAT_X1 - x) / TAPER_L)


def revolve_x(rx, n=96):
    """Solid of revolution about the battery axis from a closed (x, r) outline."""
    m = trimesh.creation.revolve(np.array([(r, x) for x, r in rx] + [(rx[0][1], rx[0][0])]), sections=n)   # about z, height = x
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))                        # z -> x
    m.apply_translation((0, Y_AX, Z_AX))
    if m.volume < 0:
        m.invert()
    return m


def wall_shape():
    """Pocket end wall in (y, z): what the lid's end strip was, trimmed 0.15..0.2 clear of body and lid."""
    up = rbox(-2, 6.75, YR_LID - 0.2, BLOCK_ZR[1]).difference(unary_union([
        Point(Y_AX, Z_AX).buffer(R_OUT + 0.15, 64), v3.BODY2D.buffer(0.15), v3.LID_FILL.buffer(0.2), rbox(-5, 0, 10.25, 99)]))
    return big(up)


def build_plug(size, marks=True):
    top_d = TOP_D[size]
    # collar: outside PLUG_R, inside the assumed taper + COLLAR_GAP, from the disc back to where it gets too thin
    xs = np.linspace(DISC_X0 - COLLAR_L, DISC_X0 + 0.01, 25)
    rin = battery_radius(xs, top_d) + COLLAR_GAP
    keep = PLUG_R - rin >= COLLAR_MIN
    assert keep.sum() >= 3, 'no room for a collar on size ' + size
    xs, rin = xs[keep], rin[keep]
    collar = revolve_x([(xs[0], PLUG_R)] + list(zip(xs, rin)) + [(xs[-1], PLUG_R)])
    collar = cut(collar, [box3(xs[0] - 1, Y_AX + 0.5, Z_AX - USB_NOTCH, DISC_X0 + 1, Y_AX + 20, Z_AX + USB_NOTCH)])
    disc = cut(tube(DISC_X0, PLUG_X1, PLUG_R), [tube(DISC_X0 - 1, PLUG_X1 + 1, PULL_D / 2, 48),
                                               box3(DISC_X0 - 1, Y_AX + 8.5, Z_AX - USB_NOTCH_END, PLUG_X1 + 1, Y_AX + 20, Z_AX + USB_NOTCH_END)])
    ring = lambda r: Point(Y_AX, Z_AX).buffer(r, 64)
    neck = unary_union([rbox(9.6, NECK_ZR[0], 16.0, NECK_ZR[1]), rbox(12.45, NECK_ZR[1] - 0.05, 16.0, 6.8)])      # upper edge of the slot, out to the wall
    lug = rbox(9.6, -NECK_ZR[1], 13.4, -NECK_ZR[0]).intersection(ring(R_OUT))                                # lower edge of the slot: stops the plug turning
    wall = wall_shape()
    block = cut(box3(BLOCK_X0, Y_AX + BLOCK_YR[0], Z_AX + BLOCK_ZR[0], WALL_X0 + 0.1, Y_AX + BLOCK_YR[1], Z_AX + BLOCK_ZR[1]),
                [prism_x(POCKET, *POCKET_X),
                 prism_y(Polygon([(BLOCK_X0 - 0.01, Z_AX + BLOCK_ZR[1] - 1.5), (BLOCK_X0 - 0.01, Z_AX + BLOCK_ZR[1] + 0.1), (BLOCK_X0 + 1.5, Z_AX + BLOCK_ZR[1] + 0.1)]),
                         Y_AX + BLOCK_YR[0] - 1, Y_AX + BLOCK_YR[1] + 1)])                                        # lead-in for the tooth when the plug goes in last
    # the block stands up from the end wall as printed, so the latch load bends it ACROSS its layers: a 45 deg buttress triples its root
    gus = extrude(Polygon([(WALL_X0 + 0.1, Y_AX + BLOCK_YR[1] - 0.1), (WALL_X0 + 0.1, Y_AX + GUSSET_YR), (WALL_X0 + 0.1 - (GUSSET_YR - BLOCK_YR[1]), Y_AX + BLOCK_YR[1] - 0.1)]),
                  BLOCK_ZR[1] - BLOCK_ZR[0], Z_AX + BLOCK_ZR[0])
    nl = cut(union([prism_x(neck, NECK_X0, PLUG_X1), prism_x(lug, NECK_X0, PLUG_X1)]), [tube(NECK_X0 - 1, DISC_X0, 11.9)])   # behind the disc they stay off the battery
    parts = [collar, disc, nl, prism_x(wall, WALL_X0, PLUG_X1), block, gus]
    plug = union(parts)
    if marks:                                                                                                 # 1 / 2 / 3 dimples on the outside face = A / B / C
        n = 'ABC'.index(size) + 1
        dots = []
        for k in range(n):
            m = trimesh.creation.cylinder(radius=0.9, height=0.6, sections=24)
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))
            m.apply_translation((PLUG_X1, Y_AX - 8.5, Z_AX + (k - (n - 1) / 2) * 3.2))
            dots.append(m)
        plug = cut(plug, dots)
    return plug


def battery_standin(size):
    """Battery with the ASSUMED tapered top for one plug size."""
    xs = np.r_[BAT_X0, np.linspace(BAT_X1 - TAPER_L, BAT_X1, 12)]
    return revolve_x([(BAT_X0, 0.0)] + [(x, float(battery_radius(x, TOP_D[size]))) for x in xs] + [(BAT_X1, 0.0)])


def moved(m, d=(0, 0, 0)):
    c = m.copy(); c.apply_translation(d); return c


def turned(m, deg, axis, point):
    c = m.copy(); c.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), axis, point)); return c


def load_printed():
    pl = json.load(open(os.path.join(OUT, 'backpack3-placement.json')))
    p = trimesh.load(os.path.join(OUT, 'backpack3-body-printed.stl'))
    return from_bed(p, np.array(pl['body']['R']), np.array(pl['body']['shift']))


def beam(L, a, w, t, lift, E=E_PETG):
    """Cantilever L long loaded at its tip; tooth at distance a from the root must rise `lift`."""
    I = w * t ** 3 / 12
    k_tip = 3 * E * I / L ** 3
    ratio = (3 * L * a ** 2 - a ** 3) / (2 * L ** 3)                 # deflection at a per unit tip deflection
    tip = lift / ratio
    return dict(I=I, k_tip=k_tip, tip=tip, F_tip=k_tip * tip, strain=1.5 * t * tip / L ** 2, k_tooth=3 * E * I / a ** 3)


if __name__ == '__main__':
    np.seterr(all='ignore')
    K = v3.under_solid()
    outer = v3.outer_solid()
    body_gen, lid_old = v3.build(K)
    body = load_printed()                                             # everything below is checked against the PRINTED body
    print('printed body:')
    d1, d2 = overlap(body, body_gen), body.volume
    sym = body.volume + body_gen.volume - 2 * d1
    print(f'  stl/backpack3-body-printed.stl put back in the design frame: {body.volume:.1f} mm3; backpack_v3.build() today: {body_gen.volume:.1f} mm3; '
          f'not shared between the two: {sym:.2f} mm3')
    assert body.is_watertight and sym < 2.0, 'the generator no longer reproduces the printed body'

    lid = build_lid(K, outer)
    lid_nt = build_lid(K, outer, tooth=False)
    plugs = {s_: build_plug(s_) for s_ in TOP_D}
    plug = plugs['B']
    s = v3.standins()
    bats = {s_: battery_standin(s_) for s_ in TOP_D}

    print('parts:')
    shifts = {'lid': v3.save('backpack31-lid.stl', lid, R_LID)}
    for s_, p in plugs.items():
        shifts['plug-' + s_] = v3.save(f'backpack31-plug-{s_}.stl', p, R_LID)
    json.dump({'note': 'design = FLIP @ R^T @ (stl - shift); see backpack_v3.py to_bed/from_bed', 'FLIP': v3.FLIP.tolist(),
               **{k: {'R': R_LID.tolist(), 'shift': v.tolist()} for k, v in shifts.items()}},
              open(os.path.join(OUT, 'backpack31-placement.json'), 'w'), indent=1)

    # ---- why the plug: which faces of the printed body can stop a lid moving down the console? ---------------------
    print('body faces (printed body) that face up the console (normal within 50 deg of -y), inside the lid\'s reach (y > seam, z > floor):')
    n, c, ar = body.face_normals, body.triangles_center, body.area_faces
    reach = (n[:, 1] < -0.64) & (c[:, 1] > Y_AX + YR_SEAM - 0.3) & (c[:, 2] > v3.FLOOR + 0.05) & (c[:, 0] > PK_X0) & (c[:, 0] < XE - 0.1)
    zones = [('inside of the battery bore: the battery fills it, only the mouth is free -> this is what the plug bears on', lambda q: np.hypot(q[:, 1] - Y_AX, q[:, 2] - Z_AX) < R_MOUTH + 0.1),
             ('bead next to the bar (45 deg, 0.55 high)', lambda q: (q[:, 1] < Y_AX + 10.3) & (q[:, 2] > Z_AX + 12.9)),
             ('back of the curb (0.8 high, the board\'s edge is 0.05 mm from it)', lambda q: (q[:, 1] > Y_AX + 21) & (q[:, 2] < v3.CURB_Z + 0.1) & (q[:, 0] < v3.HINGE_X[1] + 0.3)),
             ('sill / cable pinch at the link end (the link cable lies against it)', lambda q: (q[:, 0] > XE - 7) & (q[:, 2] < v3.SILL_Z + 0.1)),
             ('USB opening in the end wall (the board\'s connector is in it)', lambda q: q[:, 0] < PK_X0 + 0.05)]
    left = reach.copy()
    for name, f in zones:
        sel = reach & f(c)
        left &= ~sel
        print(f'    {ar[sel].sum():6.1f} mm2  {name}')
    print(f'    {ar[left].sum():6.1f} mm2  anything else  -> no catch on the body for a lid that has to slide back to come off; the plug, held by the bore, supplies one')
    assert ar[left].sum() < 3.0

    # ---- clearances -----------------------------------------------------------------------------------------------
    print('clearance checks (overlap volume, mm3; limit 0.5):')
    def clear(an, a, bn, b_, tol=0.5):
        v = overlap(a, b_)
        assert v < tol, (an, bn, v)
        return f'{bn} {v:.2f}'
    names = ('board', 'battery_plug', 'plug_a', 'plug_b', 'pigtail_a', 'pigtail_b', 'splice', 'link_cable', 'link_plug', 'flash_plug', 'cart_keepout', 'console', 'console_2mm')
    print('  (the USB plug is checked both ways round, plug_a across the battery and plug_b along it; the plug part is not checked against their combined 13 x 13 envelope, '
          'whose corners no real plug fills)')
    print('  lid: printed body ' + clear('lid', lid, 'body', body).split()[-1] + ', ' + ', '.join(clear('lid', lid, k, s[k]) for k in names) + ', ' + clear('lid', lid, 'battery', s['battery']))
    for s_, p in plugs.items():
        print(f'  plug {s_}: printed body ' + clear('plug', p, 'body', body).split()[-1] + ', lid ' + clear('plug', p, 'lid', lid).split()[-1] + ', ' +
              ', '.join(clear('plug', p, k, s[k]) for k in names if k != 'battery_plug') + ', ' + clear('plug', p, f'battery with a {TOP_D[s_]} mm top (ASSUMED taper)', bats[s_]))
    mb, ml = to_manifold(body), to_manifold(lid)
    print(f'  smallest gap: lid to printed body {mb.min_gap(ml, 1.0):.2f} mm; ' +
          '; '.join(f'plug {s_} to body {mb.min_gap(to_manifold(p), 1.0):.2f}, to lid {ml.min_gap(to_manifold(p), 1.0):.2f}, to its battery {to_manifold(bats[s_]).min_gap(to_manifold(p), 1.0):.2f}'
                    for s_, p in plugs.items()))
    assert mb.min_gap(ml, 1.0) >= 0.145
    for p in plugs.values():
        assert mb.min_gap(to_manifold(p), 1.0) >= 0.09 and ml.min_gap(to_manifold(p), 1.0) >= 0.09

    # ---- the latch, measured on the meshes ------------------------------------------------------------------------
    print('latch (measured on the meshes):')
    win = lambda m, x0, x1, y0, y1, z0, z1: trimesh.boolean.intersection([m, box3(x0, y0, z0, x1, y1, z1)], engine='manifold')
    tooth_m = win(lid, TAB_X[0], TAB_X[1], Y_AX + RAMP_YR - 0.1, Y_AX + 14, Z_AX + 10, Z_AX + _zr - 0.001)
    blk = win(plug, BLOCK_X0, XE, Y_AX + CATCH_YR, Y_AX + BLOCK_YR[1], Z_AX + BLOCK_ZR[0], Z_AX + 14)
    engage = blk.bounds[1][2] - tooth_m.bounds[0][2]
    print(f'  tooth: {tooth_m.extents[0]:.1f} wide, hangs {Z_AX + _zr - tooth_m.bounds[0][2]:.2f} below the roof; block top is {Z_AX + _zr - blk.bounds[1][2]:.2f} below the roof '
          f'-> catch overlap {engage:.2f} mm, faces {CATCH_GAP:.2f} apart, leaning {UNDERCUT:.0f} deg so that load pulls the tooth in')
    assert engage >= 1.0
    for dy in (0.3, 0.6, 1.0, 1.4, 2.0):
        v = overlap(moved(lid, (0, dy, 0)), plug)
        assert v > 0.5, ('lid is free to slide', dy, v)
    v_y = overlap(moved(lid, (0, 0.6, 0)), plug)
    v_x = [overlap(moved(plug, (dx, 0, 0)), lid) for dx in (0.5, 1.0, 2.0, 4.0)]
    assert min(v_x) > 0.2, ('plug is free to slide out', v_x)
    print(f'  lid pushed 0.6 mm down the console: {v_y:.1f} mm3 of tooth inside the plug (blocked at every step up to {LID_TRAVEL} mm); '
          f'plug pulled 0.5 / 1 / 2 / 4 mm out of the bore: {v_x[0]:.1f} / {v_x[1]:.1f} / {v_x[2]:.1f} / {v_x[3]:.1f} mm3 of it inside the lid\'s tooth (blocked)')
    # the plug in the printed body: it may only move out along the bore
    for nm, d in (('up the console', (0, -0.5, 0)), ('down the console', (0, 0.5, 0)), ('off the back', (0, 0, 0.5)), ('towards the console', (0, 0, -0.5)), ('further in', (-0.6, 0, 0))):
        v = overlap(moved(plug, d), body) + overlap(moved(plug, d), bats['B'])
        assert v > 0.3, ('plug is free to move ' + nm, v)
    rot = [overlap(turned(plug, a, (1, 0, 0), (0, Y_AX, Z_AX)), body) for a in (-3.0, 3.0)]
    assert min(rot) > 0.15, ('plug is free to turn in the bore', rot)
    print(f'  plug in the printed body: blocked 0.5 mm up, down, off the back, towards the console and further in; turned 3 deg either way in the bore it cuts '
          f'{rot[0]:.2f} / {rot[1]:.2f} mm3 of the slot\'s edges (blocked). Battery behind the disc: {DISC_X0 - BAT_X1 - 0.2:.1f}..{DISC_X0 - BAT_X1:.1f} mm of end play; '
          f'the other end is the body\'s own cap (hole {v3.PUSH_D} mm, battery {BATTERY_D}).')
    # lid as a rigid part, plug in: what can it still do?
    foot = (0, v3._yb, 1.3)
    tests = [('lifted 0.5 off the back', moved(lid, (0, 0, 0.5))), ('0.5 up the console', moved(lid, (0, -0.5, 0))),
             ('nose lifted 2 deg about the foot', turned(lid, -2.0, (1, 0, 0), foot)),
             ('foot swung out 2 deg about the nose', turned(lid, 2.0, (1, 0, 0), (0, Y_AX + YR_SEAM, Z_AX + _zr)))]
    out = []
    for nm, m in tests:
        v = overlap(m, body) + overlap(m, plug)
        assert v > 0.3, ('closed lid is free: ' + nm, v)
        out.append(f'{nm} {v:.1f}')
    print('  closed lid as a rigid part (mm3 in the way): ' + ', '.join(out))
    # the honest part: swing the power-switch end out about the tooth
    piv = ((TAB_X[0] + TAB_X[1]) / 2, Y_AX + CATCH_YR, Z_AX + _zr)
    sw = []
    for mm in (0.5, 1.0, 1.4):
        a = -np.degrees(mm / (piv[0] - PK_X0))
        m = turned(lid, a, (0, 0, 1), piv)
        sw.append((mm, overlap(m, body) + overlap(m, plug)))
    print('  NOT positively locked: swinging the power-switch end down the console about the tooth by ' + ', '.join(f'{mm} mm: {v:.1f} mm3' for mm, v in sw) +
          ' in the way (that is the body\'s 0.55 mm bead and the tooth\'s side play, nothing more). That end relies on the bead and on friction, as v3 did.')

    # ---- lid on / off with the plug, the USB plug and the wires in place ------------------------------------------
    inner = ('battery_plug', 'pigtail_a', 'pigtail_b', 'board', 'splice', 'link_cable', 'console', 'console_2mm')
    body_nb = cut(body, [box3(v3.BEAD_X[0] - 1, Y_AX + 8.0, Z_AX + v3._bb + 0.01, v3.BEAD_X[1] + 1, Y_AX + 10.2, Z_AX + _zr + 1.0)])
    steps = [(0.5, 0), (1.0, 0), (1.5, 0), (LID_TRAVEL, 0)] + [(LID_TRAVEL, t) for t in (0.5, 1.5, 4.0, 9.0, 16.0, 30.0)]
    for dy, dz in steps:
        m = moved(lid_nt, (0, dy, dz))
        for k in inner:
            clear('lid moved %g, %g' % (dy, dz), m, k, s[k])
        clear('lid moved %g, %g' % (dy, dz), m, 'body', body_nb)
        clear('lid moved %g, %g' % (dy, dz), m, 'plug', plug)
    snap = overlap(moved(lid, (0, LID_TRAVEL, 0)), plug)
    print(f'  lid off / on: {LID_TRAVEL} mm down the console, then straight off the back: {len(steps)} steps clear of printed body (bead aside), plug, board, USB plug, wires, '
          f'console on 2 and 3 mm velcro, tooth aside. With the tooth: {snap:.1f} mm3 of it in the block at the open position = the tongue is sprung up {engage:.2f} mm until it drops in.')
    for dx in (0.5, 1.5, 3.0, 6.0, 10.0, 14.0):                      # plug out / in along the bore, lid on (tooth lifted) or off
        m = moved(plug, (dx, 0, 0))
        for k, o in (('body', body), ('lid', lid_nt), ('plug_a', s['plug_a']), ('plug_b', s['plug_b']), ('battery', bats['B']), ('pigtail_a', s['pigtail_a']), ('pigtail_b', s['pigtail_b'])):
            clear('plug pulled %g' % dx, m, k, o)
    print('  plug out / in: straight along the bore, 6 steps to 14 mm, clear of printed body, lid (tooth lifted), battery, USB plug (either way round) and wires: '
          'it goes in with the USB plug already in the battery, before or after the lid.')

    # ---- beam ------------------------------------------------------------------------------------------------------
    L = TAB_YR[1] - TAB_YR[0]
    a = TAB_YR[1] - (CATCH_YR - 0.3)
    w = TAB_X[1] - TAB_X[0]
    bm = beam(L, a, w, TAB_T, engage + 0.1)
    print('latch tongue (PETG, E 2.0 GPa; printed roof-up it lies FLAT: layers run along the tongue, bending puts no load across layer lines):')
    print(f'  {w:.1f} wide x {TAB_T} thick x {L:.1f} long, tooth {a:.1f} from the root. To clear the catch the tooth rises {engage + 0.1:.2f} mm = {bm["tip"]:.2f} at the tip: '
          f'{bm["F_tip"]:.1f} N under a thumbnail, strain at the root {bm["strain"]:.1%} (limit taken as 4 %)')
    assert bm['strain'] < 0.04
    P = bm['k_tooth'] * engage
    ramp = np.arctan(TOOTH_H / (CATCH_YR + TOOTH_H * tan_u - 0.3 - RAMP_YR))
    ins = [P * (mu + np.tan(ramp)) / (1 - mu * np.tan(ramp)) for mu in MU]
    print(f'  closing: the tongue is lifted {engage:.2f} mm by the block as the lid is pressed on ({P:.1f} N at the tooth) and drops in at the end of the slide: '
          f'slide force about {MU[0] * P:.1f}..{MU[1] * P:.1f} N from this latch (friction on the block\'s flat top), plus the bead as before. '
          f'If the plug is pushed in last the tooth rides its {np.degrees(ramp):.0f} deg ramp: {ins[0]:.0f}..{ins[1]:.0f} N.')
    arm = TAB_T / 2 + engage / 2 + (Z_AX + _zr - blk.bounds[1][2])
    lift_per_N = 1.5 * arm / a                                       # equivalent tip-lifting force per N of pull (moment arm * 3 / 2a)
    print(f'  holding: the catch faces lean {UNDERCUT:.0f} deg into the load. A pull F on the lid acts {arm:.2f} mm below the tongue\'s middle and tries to lift the tooth with {lift_per_N:.2f} F; '
          f'the lean pulls it down with {tan_u:.2f} F and friction adds {MU[0]:.1f}..{MU[1]:.1f} F -> it cannot cam out (needs friction above {max(lift_per_N - tan_u, 0):.2f}). It lets go only when something breaks:')
    tw = w - 0.2
    shear_tooth = tw * (CATCH_YR - RAMP_YR) * 15.0                   # across layers: 15 MPa taken for PETG layer bond in shear
    tens_tab = w * TAB_T * 35.0
    neck_a = (NECK_ZR[1] - NECK_ZR[0]) * (PLUG_X1 - NECK_X0)
    shear_neck = neck_a * 30.0
    lever = WALL_X0 - (TAB_X[0] + TAB_X[1]) / 2                      # tooth centre above the block's root (the end wall)
    bz, by = BLOCK_ZR[1] - BLOCK_ZR[0], GUSSET_YR - BLOCK_YR[0]
    block_N = 15.0 * (bz * by ** 2 / 6) / lever                      # root bending across layers, 15 MPa layer bond
    block_bare = 15.0 * (bz * (BLOCK_YR[1] - BLOCK_YR[0]) ** 2 / 6) / lever
    weakest = min(shear_tooth, tens_tab, shear_neck, block_N)
    print(f'    tooth sheared off the tongue (layer bond, 15 MPa x {tw * (CATCH_YR - RAMP_YR):.1f} mm2): {shear_tooth:.0f} N; tongue in tension (35 MPa): {tens_tab:.0f} N; '
          f'plug\'s bridge through the slot (in-plane, 30 MPa x {neck_a:.1f} mm2): {shear_neck:.0f} N; plug\'s block bent off the end wall (across layers, 15 MPa, root {bz:.2f} x {by:.1f} with its buttress, '
          f'load {lever:.1f} mm up): {block_N:.0f} N (it would be {block_bare:.0f} N without the buttress). Estimate, +-50 %: holds about {weakest * 0.5:.0f} N for certain, {weakest:.0f} N nominal.')
    print(f'    opening: lift the tongue\'s tip {bm["tip"]:.1f} mm ({bm["F_tip"]:.1f} N) with a nail in the notch, pull the lid {LID_TRAVEL} mm down the console.')
    print('  layer directions: lid roof-up -> tongue flat (strong way), tooth hangs under it: its catch face is an upright wall, its tip sits on support (not a working face). '
          'Plug stands on its outside face -> disc, bridge, lug and end wall are loaded in the plane of their layers; the block with the catch stands UP from the end wall, '
          'so the latch load bends it across its layers (the weak way): hence the buttress. Its catch wall is an upright wall, no support anywhere.')

    # ---- walls, print, text, outside shape -------------------------------------------------------------------------
    print('wall thickness (rays straight through the material):')
    zt = Z_AX + ZR_TOP
    extra = [(TAB_X[0] - 1, TAB_X[1] + 1, Y_AX + NOTCH_YR0 - 0.2, Y_AX + TAB_YR[1] + 0.3, Z_AX + 11, zt + 0.1, 0.25, 'latch: tooth tip, tongue (1.3) and the roof beside the slots'),
                 (PK_X0, XE, Y_AX + YR_SEAM - 0.1, Y_AX + 10.4, zt - 2.1, zt + 0.1, 0.6, 'roof over the bead groove (1.1)')]
    for nm, m, allow in (('lid', lid, v3.thin_ok() + extra),):
        pts, th = v3.wall_thickness(m)
        ok = np.zeros(len(th), bool)
        notes = []
        for x0, x1, y0, y1, z0, z1, lim, what in allow:
            sel = (pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1) & (pts[:, 2] >= z0) & (pts[:, 2] <= z1) & (th < 1.2 - 0.03) & ~ok
            if sel.any():
                assert th[sel].min() >= lim - 0.03, (nm, what, th[sel].min())
                notes.append(f'{what} {th[sel].min():.2f}')
            ok |= sel
        rest = th[~ok]
        k = np.argmin(rest)
        print(f'  {nm}: thinnest wall {rest.min():.2f} mm at ({pts[~ok][k][0]:.1f}, {pts[~ok][k][1]:.1f}, {pts[~ok][k][2]:.1f}); deliberate thin spots: ' + '; '.join(notes))
        assert rest.min() >= 1.2 - 0.03, (nm, rest.min(), pts[~ok][k])
    for s_, p in plugs.items():
        pts, th = v3.wall_thickness(p, n=12000)
        print(f'  plug {s_}: thinnest wall {th.min():.2f} mm, 5th percentile {np.percentile(th, 5):.2f} (collar thins to {COLLAR_MIN} by design; disc {PLUG_X1 - DISC_X0:.2f}; bridge {PLUG_X1 - NECK_X0:.2f} x {NECK_ZR[1] - NECK_ZR[0]:.2f})')
        assert th.min() >= 0.5
    print('print check (as backpack_v3: 0.2 mm layers, 0.4 mm overhang allowed per layer):')
    for nm, m, R in [('lid, standing on its link end (as exported)', lid, R_LID)] + [(f'plug {s_}, on its outside face', p, R_LID) for s_, p in plugs.items()]:
        pm, _ = to_bed(m, R)
        r = v3.print_check(pm)
        need = r['worst'][0] > 20.0
        print(f'  {nm}: first layer {r["first"]:.0f} mm2; unsupported {r["unsup"]:.0f} mm2, bridges {r["bridge"]:.0f} (longest {r["span"]:.1f} mm), cantilever {r["cant"]:.0f} mm2'
              + ('  -> SUPPORTS' if need else '  -> no supports'))
        if nm.startswith('plug'):
            assert not need, 'plug needs support'
    raw = trimesh.load(os.path.join(OUT, 'backpack31-lid.stl'))
    mir = trimesh.Trimesh(raw.vertices * [-1, 1, 1], raw.faces[:, ::-1], process=False)
    ok_raw, ok_mir = v3.text_reads(raw), v3.text_reads(mir)
    print(f'handedness: "{v3.TEXT}" on the new lid STL reads {ok_raw:.0%} from outside, {ok_mir:.0%} on its mirror image; same rotation and frame as the v3 lid')
    assert ok_raw > 0.99 and ok_mir < 0.9
    old, new = union([body_gen, lid_old]), union([body, lid, plug])
    grown = overlap(new, old)
    add = new.volume - grown
    bo, bn = old.bounds, new.bounds
    print(f'outside shape: v3 assembled {old.extents.round(2)} mm, v3.1 with plug {new.extents.round(2)} mm; material outside the v3 envelope: {add:.1f} mm3 '
          '(all of it inside: plug and tooth); bounds unchanged: ' + str(bool(np.allclose(bo, bn, atol=0.02))))
    assert np.allclose(bo, bn, atol=0.02)
    hull_old = union([outer, v3.fin_solid()])
    stick = new.volume - overlap(new, hull_old)
    print(f'  material outside the v3 outer surface (pod + fin): {stick:.2f} mm3 -> grip, underside and ends are untouched; the only visible changes are the tongue, its two slots and the notch in the roof')
    assert stick < 1.0

    if os.environ.get('NOIMG'):
        sys.exit()
    import backpack_v3_1_images as im
    sys.modules['__main__'].blk_engage = engage
    im.render(sys.modules['__main__'], body, lid, plugs, s, bats)
