"""Backpack v4: mesh side. Run AFTER `cad run backpack_v4.py`:   ../.venv/bin/python backpack_v4_check.py

 1. reads the B-rep parts' meshes (stl/backpack4-*-design.stl, cad frame = (x, -y, z)), turns them into the design frame;
 2. cuts the body's underside with the scan contour K from backpack_v3.py (the height map), as v3 did;
 3. writes the print-oriented STLs (stl/backpack4-body.stl, -lid.stl, -cover-A/B/C.stl) and placement json;
 4. runs every clearance / closure / path / print check and prints the numbers quoted in BACKPACK_V3.md.
"""
import os, sys, json
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backpack_v3 as v3
import backpack_v4_params as P
from backpack_v4_params import *   # noqa
from backpack_v3 import box3, union, cut, overlap, to_manifold, to_bed

OUT = os.path.join(HERE, 'stl')
np.seterr(all='ignore')
for k in ('Y_AX', 'Z_AX', 'R_BORE', 'BORE_EASE', 'WALL', 'GRIP', 'POCKET_L', 'POCKET_W', 'BOARD_L', 'BOARD_W', 'BOARD_H', 'FLOOR', 'PIN_CH', 'YR_PIN', 'X0', 'PK_X0', 'PK_X1', 'USB_YR'):
    assert abs(getattr(P, k) - getattr(v3, k)) < 1e-9, k                    # the kept numbers really are v3's

# ---- the scan contour, on a grid padded far enough for the longer pack --------------------------------------
v3.PADC = 18
v3.XSP = v3.GX0 - v3.PADC * v3.G + (np.arange(v3.NX + 2 * v3.PADC) + 0.5) * v3.G
v3.U, v3.PADMASK, v3.MEASURED = v3.contour()
K = v3.under_solid()

R_BODY = v3.R_BODY                                                # print z = +x: stands on its power-switch end
R_LIDP = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]])          # roof down: half a turn about x


def load(name):
    m = trimesh.load(os.path.join(OUT, f'backpack4-{name}-design.stl'))
    m = trimesh.Trimesh(m.vertices * [1, -1, 1], m.faces[:, ::-1], process=True)
    assert m.is_volume, name
    return m


def moved(m, d):
    c = m.copy(); c.apply_translation(d); return c


def turned(m, deg, axis, point):
    c = m.copy(); c.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), axis, point)); return c


def rb(x0, x1, u0, u1, v0, v1):
    return box3(x0, Y_AX + u0, Z_AX + v0, x1, Y_AX + u1, Z_AX + v1)


def tube_x(r, x0, x1, n=96):
    return v3.tube(x0, x1, r, n)


def gap(a, b, lim=3.0):
    return to_manifold(a).min_gap(to_manifold(b), lim)


def sweep(pts, r, n=16):
    """Round cable along a polyline (spheres at the joints)."""
    parts = []
    for a, b in zip(pts[:-1], pts[1:]):
        if np.linalg.norm(b - a) > 1e-6:
            parts.append(trimesh.creation.cylinder(radius=r, segment=[a, b], sections=n))
    for p in pts[::2]:
        s = trimesh.creation.icosphere(subdivisions=1, radius=r * 1.0); s.apply_translation(p); parts.append(s)
    return union(parts)


def place_cover(c, size, phi=PHI_LOCK, dx=0.0):
    """Cover from its own frame (disc in XY, z = 0 inner face) into the design frame."""
    a = np.radians(phi)
    v = c.vertices
    r_u = v[:, 0] * np.cos(a) - v[:, 1] * np.sin(a)
    r_v = v[:, 0] * np.sin(a) + v[:, 1] * np.cos(a)
    x = X0 + LEDGE + COVER_T[size] + dx - v[:, 2]
    m = trimesh.Trimesh(np.c_[x, Y_AX + r_u, Z_AX + r_v], c.faces, process=False)
    if m.volume < 0:
        m.invert()
    return m


def build():
    raw = load('body-brep')
    body = cut(raw, [K])
    lid = load('lid')
    covers = {}
    for s_ in 'ABC':
        m = trimesh.load(os.path.join(OUT, f'backpack4-cover-{s_}-design.stl'))
        covers[s_] = trimesh.Trimesh(m.vertices, m.faces, process=True)
    return raw, body, lid, covers


def standins():
    s = {}
    xs = np.r_[BAT_X0, np.linspace(BAT_X1 - TAPER_L, BAT_X1, 8)]
    rr = np.r_[BATTERY_D / 2, np.linspace(BATTERY_D / 2, TOP_D / 2, 8)]
    s['battery'] = union([tube_x(BATTERY_D / 2, BAT_X0, BAT_X1 - TAPER_L)] +
                         [tube_x((rr[i] + rr[i + 1]) / 2, xs[i], xs[i + 1] + 0.001) for i in range(1, 8)])
    pcb0, top = YR_PIN + PIN_LEN, YR_PIN + BOARD_H
    s['board'] = union([rb(BX0, BX1, pcb0, pcb0 + 1.6, -BOARD_W / 2, BOARD_W / 2),
                        rb(BX0 + 1, BX1 - 1, YR_PIN, pcb0 + 0.1, PIN_ROW_IN, PIN_ROW_OUT), rb(BX0 + 1, BX1 - 1, YR_PIN, pcb0 + 0.1, -PIN_ROW_OUT, -PIN_ROW_IN),
                        rb(BX0, BX1, pcb0 + 1.5, top, -10.5, 10.5),
                        rb(BX0, BX1, pcb0 + 1.5, pcb0 + 2.8, -BOARD_W / 2, BOARD_W / 2),
                        rb(BX1 - 6, BX1 + USB_OVERHANG, USB_YR - 1.6, USB_YR + 1.6, -4.5, 4.5)])
    s['board_plug'] = rb(BPLUG_X0, BPLUG_X1, USB_YR - PLUG_T / 2, USB_YR + PLUG_T / 2, -PLUG_W / 2, PLUG_W / 2)
    u0 = -BATTERY_D / 2
    s['battery_plug'] = rb(PORT_X - PLUG_T / 2, PORT_X + PLUG_T / 2, u0 - (PLUG_L - PLUG_TIP), u0 - 0.2, -PLUG_W / 2, PLUG_W / 2)
    s['battery_plug_other_way'] = rb(PORT_X - PLUG_W / 2, PORT_X + PLUG_W / 2, u0 - (PLUG_L - PLUG_TIP), u0 - 0.2, -PLUG_T / 2, PLUG_T / 2)
    (pts, lab), apex = P.fitted_cable()
    s['cable_pts'], s['cable_lab'], s['cable_apex'] = pts, lab, apex
    s['cable'] = sweep(pts, CABLE_D / 2)
    for k, (i, j) in lab.items():
        s['cable: ' + k] = sweep(pts[i:j], CABLE_D / 2)
    s['flash_plug'] = rb(BPLUG_X0, BPLUG_X0 + 31.5, USB_YR - PLUG_T / 2, USB_YR + PLUG_T / 2, -PLUG_W / 2, PLUG_W / 2)
    lk = trimesh.creation.cylinder(radius=2.0, segment=[[20.0, Y_AX + LINK_YR, LINK_Z - 0.2], [XE + 12, Y_AX + LINK_YR, LINK_Z - 0.2]], sections=24)
    s['link_cable'] = lk
    s['console'] = v3.console_solid(VELCRO)
    s['console_2mm'] = v3.console_solid(VELCRO_MIN)
    s['cart_keepout'] = box3(-28.5 - 1.0, -60, -45, 28.5 + 1.0, v3.CART_Y, 90)       # a cartridge's width (57) + 1 mm each side, any height
    return s


def save(name, m, R):
    p, shift = to_bed(m, R)
    p.export(os.path.join(OUT, name))
    return p, shift


if __name__ == '__main__':
    raw, body, lid, covers = build()
    s = standins()
    cov = {k: place_cover(c, k) for k, c in covers.items()}
    cover = cov[COVER_NOM]
    PETG = 1.27
    print('parts (design frame):')
    place = {'note': 'design = FLIP @ R^T @ (stl - shift); see backpack_v3.py to_bed/from_bed', 'FLIP': v3.FLIP.tolist()}
    beds = {}
    for nm, m, R in (('body', body, R_BODY), ('lid', lid, R_LIDP)):
        beds[nm], sh = save(f'backpack4-{nm}.stl', m, R)
        place[nm] = {'R': R.tolist(), 'shift': sh.tolist()}
        print(f'  {nm}: {m.extents.round(2)} mm, {m.volume / 1000:.1f} cm3 = {m.volume / 1000 * PETG:.1f} g solid PETG, watertight {m.is_volume}; printed {beds[nm].extents.round(1)}')
    for k, c in covers.items():
        c.export(os.path.join(OUT, f'backpack4-cover-{k}.stl'))        # its own frame IS its print orientation (inner face on the bed)
        beds['cover-' + k] = c
        print(f'  cover {k}: {c.extents.round(2)} mm, {c.volume / 1000 * PETG:.2f} g, watertight {c.is_volume}')
    json.dump(place, open(os.path.join(OUT, 'backpack4-placement.json'), 'w'), indent=1)
    allp = union([body, lid, cover])
    print(f'  pack overall: x {allp.bounds[0][0]:.2f}..{allp.bounds[1][0]:.2f} ({allp.extents[0]:.1f}), y {allp.bounds[0][1]:.2f}..{allp.bounds[1][1]:.2f} ({allp.extents[1]:.1f}), '
          f'z {allp.bounds[0][2]:.2f}..{allp.bounds[1][2]:.2f}; v3.2 was 81.7 x 42.5 (+ fin to y 90.8) x 29.3 above the velcro face')

    # ---- 1. closed: overlaps and gaps ---------------------------------------------------------------------------
    print('closed, everything in place: overlap mm3 (limit 0.3) / smallest gap mm')
    FAIL = []
    def chk(an, a, bn, b, tol=0.3, mingap=None):
        v = overlap(a, b)
        g = gap(a, b) if v < 1e-3 else 0.0
        bad = v > tol or (mingap is not None and g < mingap - 0.011)
        if bad:
            FAIL.append((an, bn, round(v, 2), round(g, 2)))
        return f'{bn} {v:.2f}/{g:.2f}' + (' <-- FAIL' if bad else '')
    inside = ('battery', 'board', 'board_plug', 'battery_plug', 'battery_plug_other_way', 'cable', 'link_cable', 'console', 'console_2mm')
    print('  lid:   ' + chk('lid', lid, 'body', body, mingap=0.0) + ', ' + chk('lid', lid, 'cover', cover) + ', ' + ', '.join(chk('lid', lid, k, s[k]) for k in inside))
    print('  body:  ' + ', '.join(chk('body', body, k, s[k]) for k in inside))
    for k in 'ABC':
        print(f'  cover {k}: ' + chk('cover', cov[k], 'body', body) + ', ' + chk('cover', cov[k], 'lid', lid) + ', ' + chk('cover', cov[k], 'board', s['board']) + ', ' +
              (chk('cover', cov[k], 'battery', s['battery']) if k == COVER_NOM else f'battery (nominal position is for {COVER_NOM})'))
    print('  cable: ' + ', '.join(chk('cable', s['cable'], k, s[k]) for k in ('battery', 'board', 'console', 'console_2mm', 'cart_keepout')))
    print('  plugs: battery plug to cart keep-out ' + chk('bplug', s['battery_plug'], 'cart', s['cart_keepout']) + '; board plug to body ' + chk('p', s['board_plug'], 'body', body))

    # ---- 2. the lid as a rigid part: what holds it ----------------------------------------------------------------
    def blocked(m, others=(body,)):
        return sum(overlap(m, o) for o in others)
    def play(vec, lim=3.0, others=(body,), part=lid):
        """How far the part moves along vec before 0.05 mm3 of it is in the way."""
        vec = np.array(vec, float) / np.linalg.norm(vec)
        lo, hi = 0.0, lim
        if blocked(moved(part, vec * lim), others) < 0.05:
            return lim
        for _ in range(12):
            mid = (lo + hi) / 2
            if blocked(moved(part, vec * mid), others) < 0.05: lo = mid
            else: hi = mid
        return lo
    print('lid, closed, as a rigid part: free play before it meets the body (mm):')
    dirs = [('off the back (+z)', (0, 0, 1)), ('towards the console (-z)', (0, 0, -1)), ('down the console (+y)', (0, 1, 0)), ('up the console (-y)', (0, -1, 0)),
            ('towards the link end (+x, closing stop)', (1, 0, 0)), ('towards the power-switch end (-x, the latch)', (-1, 0, 0)),
            ('diagonal off the back and down the console', (0, 1, 1)), ('diagonal off the back and up the console', (0, -1, 1))]
    pl = {}
    for nm, d in dirs:
        pl[nm] = play(d)
        print(f'  {nm}: {pl[nm]:.2f}')
        assert pl[nm] < 0.75, ('lid is free', nm)
    foot = (0, Y_AX + FACE_U0, 3.0); top = (0, Y_AX + RAIL_C, Z_AX + 17.0); mid = (0, Y_AX + 8, Z_AX)
    rot = [('roof edge lifted 2 deg about the foot rail', turned(lid, -2.0, (1, 0, 0), foot)), ('roof edge pressed 2 deg about the foot rail', turned(lid, 2.0, (1, 0, 0), foot)),
           ('foot swung out 2 deg about the top rail', turned(lid, 2.0, (1, 0, 0), top)), ('foot swung in 2 deg about the top rail', turned(lid, -2.0, (1, 0, 0), top)),
           ('link end swung down the console 1.5 deg (about z)', turned(lid, 1.5, (0, 0, 1), (X0, Y_AX + 8, 0))), ('link end swung up the console 1.5 deg', turned(lid, -1.5, (0, 0, 1), (X0, Y_AX + 8, 0))),
           ('link end lifted 1.5 deg (about y)', turned(lid, -1.5, (0, 1, 0), (X0, 0, Z_AX + 19))), ('switch end lifted 1.5 deg', turned(lid, 1.5, (0, 1, 0), (XE, 0, Z_AX + 19)))]
    for nm, m in rot:
        v = blocked(m)
        print(f'  {nm}: {v:.1f} mm3 in the way')
        assert v > 0.5, ('lid can pivot', nm)

    # ---- 3. the latch ----------------------------------------------------------------------------------------------
    print('latch (tab in the roof edge, window over the post):')
    tabbox = rb(SKIRT_X1 + 0.001, XE + 1, TAB_U[0] - 1, TAB_U[1] + TAB_SLIT / 2, RAIL_TOP_V - 1, ROOF_V1 + 1)
    tab = trimesh.boolean.intersection([lid, tabbox], engine='manifold')
    lid_rigid = cut(lid, [tabbox])
    postbox = rb(POST_X[0] - 3, RAIL_X1 + 0.001, POST_U[0] - 0.01, POST_U[1] + 0.01, BAR_V0 - 0.5, POST_V1 + 0.1)
    post = trimesh.boolean.intersection([body, postbox], engine='manifold')
    v1 = overlap(moved(tab, (-CATCH_GAP - 0.5, 0, 0)), body)
    area = v1 / 0.5
    eng_v = POST_V1 - BAR_V0
    print(f'  catch: cross-bar {BAR_X1 - WIN_X[1]:.1f} long x {TAB_U[1] - TAB_U[0]:.1f} wide, hangs {ROOF_V0 - BAR_V0:.2f} below the roof underside; the post stands {POST_V1 - RAIL_TOP_V:.2f} above the rail, '
          f'flush with the roof top. Faces overlap {eng_v:.2f} mm in height x {POST_U[1] - POST_U[0]:.1f} wide = {area:.1f} mm2 (measured on the meshes), both square to the pull, {CATCH_GAP:.2f} apart when the lid is on its stop')
    assert area > 7.0
    for dx in (0.6, 1.0, 2.0, 4.0):
        assert overlap(moved(lid, (-dx, 0, 0)), body) > 0.5
    # tab lifted: rotate it about its root
    root = (SKIRT_X1, 0, Z_AX + (TAB_V0 + ROOF_V1) / 2)
    xm = (WIN_X[1] + BAR_X1) / 2
    need = None
    for lift in np.arange(1.6, 3.2, 0.1):
        t = turned(tab, -np.degrees(lift / (xm - SKIRT_X1)), (0, 1, 0), root)
        if max(overlap(moved(t, (-dx, 0, 0)), body) for dx in (0.0, 0.5, 1.0, 2.5, 5.0, 8.0)) < 0.02:
            need = lift; break
    print(f'  release: cross-bar lifted {need:.1f} mm (tab turned about its root) clears the post over the whole first 8 mm of travel')
    L = xm - SKIRT_X1; w = TAB_U[1] - TAB_U[0] - 0.0; t_ = ROOF_V1 - TAB_V0; E = 2000.0
    I = w * t_ ** 3 / 12
    F_lift = 3 * E * I * need / L ** 3
    strain = 1.5 * t_ * need / L ** 2
    print(f'  tab: {w:.1f} wide x {t_:.1f} thick x {L:.1f} long to the cross-bar (PETG, E 2.0 GPa, printed flat on the bed with its layers along it): {F_lift:.1f} N under a thumbnail to lift it {need:.1f} mm, strain at the root {strain:.1%} (limit 4 %)')
    strap = (WIN_U[0] - TAB_U[0]) + (TAB_U[1] - WIN_U[1])
    F_strap = strap * t_ * 35.0
    F_bar = (BAR_X1 - WIN_X[1]) * (POST_U[1] - POST_U[0]) * 0 + 2 * (BAR_X1 - WIN_X[1]) * (ROOF_V1 - BAR_V0) * 25.0      # bar sheared out of the two straps
    F_bear = area * 45.0
    F_post = (POST_U[1] - POST_U[0]) * (POST_X[1] - POST_X[0] + (POST_V1 - RAIL_TOP_V)) * 15.0                           # post sheared off the rail along a layer-crossing plane, bond-limited
    print(f'  strength against a push on the lid towards the power-switch end: straps beside the window in tension ({strap:.1f} x {t_:.1f} mm2 x 35 MPa) {F_strap:.0f} N; cross-bar sheared out of the straps {F_bar:.0f} N; '
          f'bearing on the post {F_bear:.0f} N; post sheared off the rail (layer bond 15 MPa) {F_post:.0f} N -> the post goes first, at roughly {min(F_strap, F_bar, F_bear, F_post):.0f} N; say {0.5 * min(F_strap, F_bar, F_bear, F_post):.0f} N for certain')
    print(f'  line of action: the cross-bar meets the post at {(BAR_V0 + POST_V1) / 2 - (TAB_V0 + ROOF_V1) / 2:+.2f} mm from the tab\'s mid-plane -> the pull runs straight along the tab; nothing levers the catch up (that is what a tooth under a tongue does)')

    # ---- 4. lid on / off -----------------------------------------------------------------------------------------------
    travel = XE - X0 + 2
    steps = [0.2, 0.5, 1, 2, 3, 5, 8, 12, 18, 25, 35, 45, 55, 65, 75, 85, travel]
    things = [('body', body), ('cover', cover)] + [(k, s[k]) for k in ('board', 'board_plug', 'battery_plug', 'cable', 'link_cable', 'console', 'console_2mm', 'battery')]
    worst = {}
    for st in steps:
        m = moved(lid_rigid, (-st, 0, 0))
        for nm, o in things:
            worst[nm] = max(worst.get(nm, 0.0), overlap(m, o))
    print(f'lid off / on (slides {travel:.0f} mm along the bar towards the power-switch end), rigid part of the lid, {len(steps)} positions, worst overlap mm3: ' + ', '.join(f'{k} {v:.2f}' for k, v in worst.items()))
    assert max(worst.values()) < 0.3, worst
    tw = [overlap(moved(tab, (-st, 0, 0)), body) for st in (0.2, 2, 5, 8, 12, 30, 60)]
    print('  the tab itself, not lifted, at 0.2 / 2 / 5 / 8 / 12 / 30 / 60 mm: ' + ' / '.join(f'{v:.1f}' for v in tw) + ' mm3 in the post (it has to be lifted for the first 8 mm; after that it rides clear over the rail)')
    assert tw[0] < 0.02 and tw[1] > 0.5 and tw[4] < 0.05

    # ---- 5. end cover -----------------------------------------------------------------------------------------------------
    print('battery end cover (bayonet):')
    c0 = covers[COVER_NOM]
    T = COVER_T[COVER_NOM]
    rr = np.hypot(c0.vertices[:, 0], c0.vertices[:, 1])
    ear_r = rr.max()
    print(f'  ears reach r {ear_r:.2f}; seat bore r {R_SEAT}; grooves r {R_GROOVE} -> each ear lies {ear_r - R_SEAT:.2f} mm over the ledge, {2 * EAR_HALF:.0f} deg = {np.radians(2 * EAR_HALF) * (ear_r + R_SEAT) / 2:.1f} mm wide; ledge {LEDGE} mm of solid collar standing on the bed')
    out = play((-1, 0, 0), others=(body,), part=cover)
    inn = play((1, 0, 0), others=(body, s['battery']), part=cover)
    print(f'  locked: pulled out {out:.2f} mm it is on the ledge; pushed in {inn:.2f} mm it is on the battery')
    assert out < 0.3
    def turn_play(sgn):
        lo = 0.0
        for a in np.arange(0.25, 12, 0.25):
            if overlap(place_cover(c0, COVER_NOM, PHI_LOCK + sgn * a), body) > 0.05:
                return lo
            lo = a
        return lo
    un, lk = turn_play(+1), turn_play(-1)
    print(f'  locked: turns {un:.2f} deg towards open before a latch tooth is on the wall of its channel, {lk:.2f} deg the other way before an ear is on the end of its groove '
          f'({np.radians(un) * R_EAR:.2f} / {np.radians(lk) * R_EAR:.2f} mm at the rim)')
    assert un < 3.0 and lk < 3.0
    # without the teeth (arms squeezed): the way in and round
    teeth = []
    for k in (0, 180):
        a = np.radians(np.linspace(k + TOOTH_TH[0] - 1, k + TOOTH_TH[1] + 1, 12))
        from shapely.geometry import Polygon as SPoly
        ring = [(float((R_COVER + 0.02) * np.cos(q)), float((R_COVER + 0.02) * np.sin(q))) for q in a] + [(float(20.0 * np.cos(q)), float(20.0 * np.sin(q))) for q in a[::-1]]
        e = trimesh.creation.extrude_polygon(SPoly(ring), 12.0); e.apply_translation((0, 0, -2)); teeth.append(e)
    c_nt = cut(c0, teeth)
    wi = max(overlap(place_cover(c_nt, COVER_NOM, PHI_CHAN, dx), body) for dx in (-9, -6, -4, -2, -1, -0.5, 0.0))
    wr = max(overlap(place_cover(c_nt, COVER_NOM, p_), body) for p_ in np.linspace(PHI_CHAN, PHI_LOCK, 12))
    wt = overlap(place_cover(c0, COVER_NOM, PHI_CHAN, 0.0), body)
    print(f'  in and round (latch arms squeezed = cover without its teeth): straight in through the channels {wi:.2f} mm3, then {PHI_CHAN - PHI_LOCK:.0f} deg clockwise {wr:.2f} mm3 in the way. '
          f'With the teeth out at the entry position {wt:.1f} mm3 (they must be squeezed {R_EAR - R_SEAT:.1f} mm: the lead-in cones on the bed end do it as the cover is pushed in)')
    assert wi < 0.1 and wr < 0.1
    La = np.radians(ARM_TH1 - TOOTH_TH[1] + (TOOTH_TH[1] - TOOTH_TH[0]) / 2) * (ARM_R[0] + ARM_R[1]) / 2
    ta = ARM_R[1] - ARM_R[0]
    d_ = R_EAR - R_SEAT + 0.3
    Ia = T * ta ** 3 / 12
    print(f'  latch arms: {ta:.1f} x {T:.1f} mm, {La:.1f} mm long round the rim (printed flat, bending in the plane of the bed): {3 * E * Ia * d_ / La ** 3:.1f} N each to squeeze {d_:.1f} mm, strain {1.5 * ta * d_ / La ** 2:.1%}. '
          f'At rest when locked: nothing relies on their spring force staying up')
    ear_shear = 2 * np.radians(2 * EAR_HALF) * R_COVER * T * 30.0
    ledge_shear = 2 * np.radians(2 * EAR_HALF) * R_SEAT * LEDGE * 15.0
    disc_bend = 30.0 * (2 * SLIT_R0) * T ** 2 / 6 / (2 * R_COVER / 4)
    print(f'  strength against the battery pushing out: ears sheared off the disc {ear_shear:.0f} N; ledge sheared (bond-limited) {ledge_shear:.0f} N; disc bent between the ears {disc_bend:.0f} N -> about {min(ear_shear, ledge_shear, disc_bend):.0f} N; '
          f'the battery weighs 0.9 N, a 1 m drop onto the link end is of the order of 50..100 N for a few ms')
    # battery in and out
    wb = max(overlap(moved(s['battery'], (-st, 0, 0)), body) for st in (0, 1, 5, 10, 20, 40, 60, 78))
    print(f'  battery slides in / out of the power-switch end: {wb:.2f} mm3 in the way over 78 mm; end play between lip and cover {BAT_SLACK + LIP_GAP:.2f} mm with cover {COVER_NOM} '
          f'(A {COVER_T["A"] - COVER_T[COVER_NOM]:+.1f}, C {COVER_T["C"] - COVER_T[COVER_NOM]:+.1f} mm); the slot for its USB plug is {WIN_X0:.1f}..open end = {PORT_X - 4 - WIN_X0:.1f} mm more than the plug needs towards the switch end')
    assert wb < 1.2

    # ---- 6. cable, plugs, cartridge --------------------------------------------------------------------------------------
    pts, lab = s['cable_pts'], s['cable_lab']
    print(f'cable ({CABLE_L:.0f} mm tip to tip, plugs {PLUG_L:.0f} mm, {CABLE_L - 2 * PLUG_L:.0f} mm flexible, {CABLE_D:.0f} mm thick, bends {BEND_R:.0f} mm on the centre line):')
    tot = 0
    for k, (i, j) in lab.items():
        seg = pts[i:j]; ln = P.path_len(seg); tot += ln
        print(f'  {k}: {ln:.0f} mm; x {seg[:, 0].min():.1f}..{seg[:, 0].max():.1f}, y {seg[:, 1].min():.1f}..{seg[:, 1].max():.1f}, z {seg[:, 2].min():.1f}..{seg[:, 2].max():.1f} (centre line)')
    inside_len = P.path_len(pts[lab['in the hood'][0]:lab['in the hood'][1]])
    print(f'  total flexible {tot:.0f} mm: {inside_len:.0f} inside the lid, {tot - inside_len:.0f} outside in two loops; plugs: board\'s {PLUG_L - PLUG_TIP:.1f} mm body entirely under the lid, battery\'s entirely outside. Hairpin apex at x {s["cable_apex"] - BEND_R:.1f} (the hood is clear to x {PK_X0:.1f}: room for {2 * (s["cable_apex"] - BEND_R - PK_X0 - 3):.0f} mm more)')
    bp = s['battery_plug']
    cab_top = s['cable: top loop (outside)']
    print(f'  REACH UP THE CONSOLE: battery plug body y {bp.bounds[0][1]:.1f}..{bp.bounds[1][1]:.1f} (the console\'s top edge is y 0), x {bp.bounds[0][0]:.1f}..{bp.bounds[1][0]:.1f}, z {bp.bounds[0][2]:.1f}..{bp.bounds[1][2]:.1f}; '
          f'cable loop to y {cab_top.bounds[0][1]:.1f}, z up to {cab_top.bounds[1][2]:.1f}, x {cab_top.bounds[0][0]:.1f}..{cab_top.bounds[1][0]:.1f}')
    Hm = v3.HMAP - v3.H_FLAT
    shelf = np.nanmax(Hm[:int(22 / 0.5), :])
    print(f'  cartridge: slot opening |x| < ~28 (scan), a cartridge is 57 wide -> the plug\'s inner edge is {bp.bounds[0][0] - 28.5:.1f} mm outside it. The shell round the slot is at most {shelf:.1f} mm relative to the flat back '
          f'(scan, y < 22), so the plug\'s underside is {bp.bounds[0][2] + VELCRO_MIN - shelf:.1f} (2 mm velcro) .. {bp.bounds[0][2] + VELCRO - shelf:.1f} mm (3 mm) above it and {bp.bounds[0][2] + VELCRO_MIN:.1f}..{bp.bounds[0][2] + VELCRO:.1f} above the flat back\'s level')
    for nm in ('battery_plug', 'cable'):
        print(f'  {nm}: gap to the console on 2 mm velcro {gap(s[nm], s["console_2mm"], 30.0):.1f} mm, to a 59 mm wide cartridge / camera column of any height {gap(s[nm], s["cart_keepout"], 30.0):.1f} mm')

    # ---- 7. print checks -----------------------------------------------------------------------------------------------------
    print('print check (0.2 mm layers, 0.4 mm overhang allowed per layer; v3\'s own slicer-independent check):')
    for nm in ('body', 'lid', 'cover-B'):
        r = v3.print_check(beds[nm] if nm != 'cover-B' else moved(beds[nm], -beds[nm].bounds[0]))
        print(f'  {nm}: first layer {r["first"]:.0f} mm2; unsupported {r["unsup"]:.0f} mm2, of which bridges {r["bridge"]:.0f} (longest {r["span"]:.1f} mm), cantilever {r["cant"]:.0f} mm2 (worst layer {r["worst"][0]:.0f} mm2 at {r["worst"][1]:.1f} mm)')
    print('wall thickness (rays straight through the material), share of sampled wall under 1.0 / 0.8 mm:')
    for nm, m in (('body', body), ('lid', lid), ('cover', cover)):
        pts_, th = v3.wall_thickness(m, 20000)
        k = np.argsort(th)[:3]
        print(f'  {nm}: {np.mean(th < 1.0):.1%} / {np.mean(th < 0.8):.1%}; thinnest {th.min():.2f} at ' + '; '.join(f'({p_[0]:.1f}, {p_[1] - Y_AX:.1f}, {p_[2] - Z_AX:.1f})' for p_ in pts_[k]) + ' (x, u, v)')
    # ---- 8. assembly and service with the pack on the console, lid off ---------------------------------------------------
    print('assembly / service, lid off, pack on the console:')
    wb_ = max(max(overlap(moved(s['board'], (d, 0, 0)), o) for o in (body, s['console_2mm'])) for d in (0.0, 0.5, 2, 5, 10, 20, 30, 40, 50, 58, 70))
    print(f'  board, wires on, slides into its pocket from the link end along the pin channels (70 mm, past the open end): worst {wb_:.2f} mm3 in the way (limit 0.3). '
          f'It cannot drop in from the side: the foot rail stands {RAIL2_TOP_Z - (Z_AX - BOARD_W / 2):.1f} mm above the board\'s lower edge')
    assert wb_ < 0.3, 'board cannot get in'
    wp_ = max(max(overlap(moved(s['board_plug'], (d, 0, 0)), o) for o in (body, s['console_2mm'])) for d in (0.0, 2, 4, 7, 10, 20))
    print(f'  board-end USB plug pulls straight out towards the link end (20 mm): {wp_:.2f} mm3 in the way; a second cable\'s plug for flashing goes in the same way')
    assert wp_ < 0.3
    wbp = max(max(overlap(moved(s['battery_plug'], (0, -d, 0)), o) for o in (body, s['console_2mm'], s['cart_keepout'])) for d in (0.0, 2, 4, 7, 10, 20))
    print(f'  battery-end USB plug pulls straight out up the console (20 mm): {wbp:.2f} mm3 in the way (lid on or off: the lid is {gap(lid, s["battery_plug"], 30.0):.1f} mm from it)')
    assert wbp < 0.3
    print(f'  AA door (estimated y {v3.DOOR[2]:.0f}..{v3.DOOR[3]:.0f}): the pack ends at y {max(body.bounds[1][1], lid.bounds[1][1]):.1f} -> {v3.DOOR[2] - max(body.bounds[1][1], lid.bounds[1][1]):.1f} mm short of it (v3.2 body ended at y 70.0)')
    print(f'  overall, as the hand meets it: {lid.bounds[1][0] - lid.bounds[0][0]:.1f} long x {max(body.bounds[1][1], lid.bounds[1][1]) - min(body.bounds[0][1], lid.bounds[0][1]):.1f} x {lid.bounds[1][2]:.1f} above the velcro face '
          f'(v3.2: 81.7 x 42.5 x 29.3); plus the battery plug and cable loop above it on the link-port side (x {bp.bounds[0][0]:.1f}..{bp.bounds[1][0]:.1f}), nothing on the other side or below')
    # ---- 9. tolerance: every catch with the stated print error -------------------------------------------------------------
    print('tolerance (each catch with +-0.4 mm on its engagement, which is worse than this printer\'s +-0.15 typical):')
    r1 = (HEAD_HALF - NECK_HALF) - FIT * np.sqrt(2) - (SKIRT_V0 - PLINTH_V)
    r2 = (RAIL2_TOP_U - RAIL2_FLANK_U) - (TOE_U - RAIL2_FLANK_U)
    print(f'  top rail: head overlaps the lid\'s jaws {r1:.2f} mm each side -> {r1 - 0.4:.2f} at worst; flank clearance {pl["off the back (+z)"]:.2f} mm (measured play off the back)')
    print(f'  foot rail: toe under the flank {r2:.2f} mm -> {r2 - 0.4:.2f} at worst; play down / up the console {pl["down the console (+y)"]:.2f} / {pl["up the console (-y)"]:.2f} mm (measured)')
    print(f'  latch: {eng_v:.2f} mm -> {eng_v - 0.4:.2f} at worst; lift needed {need:.1f} -> {need + 0.4:.1f} mm at {F_lift * (need + 0.4) / need:.1f} N')
    print(f'  cover ears: {ear_r - R_SEAT:.2f} mm -> {ear_r - R_SEAT - 0.4:.2f} at worst; ear to groove {R_GROOVE - ear_r:.2f} mm radial')
    print('FAILS:', FAIL)
