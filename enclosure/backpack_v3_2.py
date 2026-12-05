"""Backpack v3.2: v3.1 plus a SECOND positive latch at the power-switch end. The body is reprinted.
Run: .venv/bin/python enclosure/backpack_v3_2.py        (NOIMG=1 skips the pictures)

Nothing of v3 / v3.1 is overwritten: this imports backpack_v3 (body) and backpack_v3_1 (lid builder, plug) and writes
stl/backpack32-body.stl and stl/backpack32-lid.stl. The plugs are the v3.1 files, unchanged (checked here against the new body).

  body  the v3 body with three cuts, all in its seat next to the bar, nothing else:
        - a catch pocket next to the power-switch end wall (1.4 deep; its far wall leans 8 deg and is the catch),
        - a thumbnail scoop in the top edge in front of it (ramps down into the pocket),
        - the 0.55 mm bead is gone (it was the lock that failed; nothing uses it now).
  lid   the v3.1 lid plus a second tongue along its power-switch edge: same length (10.9), thickness (1.3), tooth
        (1.35) and lean (8 deg) as the first, 2.3 wide because the text starts 3.3 mm from that edge. Its tip reaches
        1 mm past the roof's edge, over the body's scoop, so that the wall its tooth pulls on is 1.9 mm thick. The groove for the bead is gone: the roof's underside is plain.
"""
import os, sys, json
import numpy as np
import trimesh
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backpack_v3 as v3
import backpack_v3_1 as N
from backpack_v3 import (prism_x, prism_y, box3, union, cut, overlap, A, to_bed, to_manifold, Y_AX, Z_AX, XE, PK_X0, YR_SEAM, ZR_TOP,
                         LID_TRAVEL, R_LID, R_BODY, OUT)
from backpack_v3_1 import moved, turned, TAB_X, TAB_T, TAB_SLOT, TOOTH_H, UNDERCUT, CATCH_GAP, POCKET_DEPTH, CATCH_YR, RAMP_YR, TAB_YR, tan_u, _zr

LX0 = PK_X0 + 0.2                                    # the lid's power-switch edge (0.2 from the end wall)
TAB2_X = (LX0, LX0 + 2.3)                            # second tongue: along that edge, so it needs one slot only
TAB2_L = TAB_YR[1] - TAB_YR[0]                       # 10.9, as the first
TIP_OVER = 1.0                                       # the tongue's tip reaches this far past the roof's edge, over the body's scoop ...
TAB2_YR = (YR_SEAM - TIP_OVER, YR_SEAM - TIP_OVER + TAB2_L)
CATCH2_YR = 7.9                                      # ... so that the catch sits here and the wall it pulls on is 1.9..2.1 thick (the seat ends at yr 10.1, pin channel)
RAMP2_YR = CATCH2_YR - (CATCH_YR - RAMP_YR)          # same tooth as the first, moved
_bb = v3._bb                                          # 13.1: top of the body's seat
POCKET2_X = (PK_X0 + 0.01, TAB2_X[1] + 0.15)         # from the end wall to 0.25 past the tooth
SCOOP2 = (PK_X0 + 0.01, -31.0, 4.4, YR_SEAM - 0.2)   # x0, x1, yr0, yr1 of the thumbnail scoop in the body's top edge
SCOOP2_ZR = (13.5, 12.62)                            # its floor: at yr0, at yr1 (ramps down towards the tongue's tip)
TIP_CHAMFER = 0.5                                    # under the tongue's tip, for the nail

_dy = CATCH2_YR - CATCH_YR
TOOTH2 = Polygon([(y + _dy, z) for y, z in N.TOOTH.exterior.coords[:-1]])
_pw2 = CATCH2_YR + CATCH_GAP + (_zr - _bb) * tan_u
_ps = RAMP2_YR - 0.45                                # the pocket's floor follows the tooth's ramp (0.3 under it): full depth only where the bar wall under it is 1.5 or more
POCKET2 = Polygon([A(_ps, _zr - 0.15), A(_ps + (CATCH_YR - RAMP_YR) + 0.1, _bb - POCKET_DEPTH), A(_pw2 + POCKET_DEPTH * tan_u, _bb - POCKET_DEPTH), A(_pw2, _bb), A(_pw2, _bb + 2.5), A(_ps, _bb + 2.5)])


def build_body(K=None):
    body, _ = v3.build(K)
    zt = Z_AX + ZR_TOP
    bead = box3(v3.BEAD_X[0] - 1, Y_AX + 8.0, Z_AX + _bb + 0.001, v3.BEAD_X[1] + 1, Y_AX + 10.2, Z_AX + _zr + 1.0)
    # pocket: a prism along x (upright as printed); its end that prints last is cut at 45 deg so nothing hangs
    x0, x1 = POCKET2_X
    zb = Z_AX + _bb - POCKET_DEPTH
    pocket = trimesh.boolean.intersection([prism_x(POCKET2, x0, x1 + POCKET_DEPTH + 0.6),
                                           prism_y(Polygon([(x0 - 1, zb - 1), (x1 - 1, zb - 1), (x1 + POCKET_DEPTH + 1.5, zb + POCKET_DEPTH + 1.5), (x0 - 1, zb + POCKET_DEPTH + 1.5)]), Y_AX, Y_AX + 12)],
                                          engine='manifold')
    sx0, sx1, y0, y1 = SCOOP2
    z0, z1 = Z_AX + SCOOP2_ZR[0], Z_AX + SCOOP2_ZR[1]
    scoop = trimesh.boolean.intersection([prism_x(Polygon([(Y_AX + y0, zt + 1), (Y_AX + y0, z0), (Y_AX + y1, z1), (Y_AX + y1, zt + 1)]), sx0, sx1 + 3),
                                          prism_y(Polygon([(sx0 - 1, z1 - 1), (sx1 - (z0 - z1), z1 - 1), (sx1 + (zt + 1 - z0), zt + 1), (sx0 - 1, zt + 1)]), Y_AX, Y_AX + 12)],
                                         engine='manifold')                                           # 45 deg at the end that prints last, like v3's notches
    return cut(body, [bead, pocket, scoop])


def build_lid(K, outer=None, tooth=True):
    zt = Z_AX + ZR_TOP
    cuts = [box3(TAB2_X[1], Y_AX + TAB2_YR[0] - 1, Z_AX + _zr - 1, TAB2_X[1] + TAB_SLOT, Y_AX + TAB2_YR[1], zt + 1),              # the one slot
            box3(TAB2_X[0] - 1, Y_AX + YR_SEAM - 1, Z_AX + _zr + TAB_T, TAB2_X[1] + 0.01, Y_AX + TAB2_YR[1], zt + 1)]             # tongue thinned from the top
    tip = prism_x(Polygon([A(TAB2_YR[0], _zr + TIP_CHAMFER), A(TAB2_YR[0] + TIP_CHAMFER, _zr), A(YR_SEAM + 0.3, _zr), A(YR_SEAM + 0.3, _zr + TAB_T), A(TAB2_YR[0], _zr + TAB_T)]),
                  TAB2_X[0], TAB2_X[1])                                                                                            # the part of the tongue past the roof's edge
    lid = N.build_lid(K, outer, tooth=tooth, bead=False, extra_cuts=cuts, extra_parts=[prism_x(TOOTH2, TAB2_X[0] + 0.1, TAB2_X[1] - 0.1)])
    return union([lid, tip])


def sprung2(lid, lift, dy=0.0):
    """Lid moved dy with the SECOND tongue bent up `lift` at its tooth (for pictures)."""
    m = lid.copy(); m.apply_translation((0, dy, 0))
    v = m.vertices.copy()
    root, tip = Y_AX + TAB2_YR[1] + dy, Y_AX + TAB2_YR[0] + dy
    sel = (v[:, 0] < TAB2_X[1] + 0.02) & (v[:, 1] < root) & (v[:, 2] > Z_AX + 11)
    t = np.clip((root - v[sel, 1]) / (root - tip), 0, 1.05)
    a = (root - (Y_AX + CATCH2_YR + dy)) / (root - tip)
    v[sel, 2] += lift * (1.5 * t ** 2 - 0.5 * t ** 3) / (1.5 * a ** 2 - 0.5 * a ** 3)
    return trimesh.Trimesh(v, m.faces, process=False)


if __name__ == '__main__':
    np.seterr(all='ignore')
    K = v3.under_solid()
    outer = v3.outer_solid()
    body_v3, lid_v3 = v3.build(K)
    body = build_body(K)
    lid = build_lid(K, outer)
    lid_nt = build_lid(K, outer, tooth=False)
    lid_t1 = N.build_lid(K, outer, tooth=True, bead=False, extra_cuts=[], extra_parts=[])            # only the link-end tooth (for the one-at-a-time check)
    lid_t2 = union([lid_nt, prism_x(TOOTH2, TAB2_X[0] + 0.1, TAB2_X[1] - 0.1)])                       # only the new tooth
    plugs = {s_: N.build_plug(s_) for s_ in N.TOP_D}
    plug = plugs['B']
    s = v3.standins()
    bats = {s_: N.battery_standin(s_) for s_ in N.TOP_D}

    print('parts:')
    shifts = {'body': v3.save('backpack32-body.stl', body, R_BODY), 'lid': v3.save('backpack32-lid.stl', lid, R_LID)}
    json.dump({'note': 'design = FLIP @ R^T @ (stl - shift); see backpack_v3.py to_bed/from_bed', 'FLIP': v3.FLIP.tolist(),
               'body': {'R': R_BODY.tolist(), 'shift': shifts['body'].tolist()}, 'lid': {'R': R_LID.tolist(), 'shift': shifts['lid'].tolist()}},
              open(os.path.join(OUT, 'backpack32-placement.json'), 'w'), indent=1)
    for s_, p in plugs.items():                                       # the v3.1 plug files are used as they are: prove they are what this run builds
        q = trimesh.load(os.path.join(OUT, f'backpack31-plug-{s_}.stl'))
        assert abs(q.volume - p.volume) < 0.05 and np.allclose(q.extents, to_bed(p, R_LID)[0].extents, atol=0.01), 'plug STL differs from v3.1'
    print('  plugs: stl/backpack31-plug-A/B/C.stl reused unchanged (same volume and size as built here)')

    # ---- what changed on the body ------------------------------------------------------------------------------------
    gone = body_v3.volume - overlap(body_v3, body)
    added = body.volume - overlap(body_v3, body)
    region = box3(PK_X0 - 0.01, Y_AX + 4.3, Z_AX + _bb - POCKET_DEPTH - 0.05, XE, Y_AX + 10.25, Z_AX + ZR_TOP + 1)
    removed = cut(body_v3, [body])
    outside = removed.volume - overlap(removed, region) if removed.volume > 1e-6 else 0.0
    print(f'body vs the printed v3 body: {gone:.1f} mm3 removed, {added:.2f} mm3 added; removed material outside the seat strip next to the bar (yr 4.3..10.25, above the pocket floor): {outside:.3f} mm3')
    assert added < 0.01 and outside < 0.01
    mbore = lambda b_: to_manifold(trimesh.boolean.intersection([b_, v3.tube(v3.BAT_X0, XE, N.R_MOUTH + 0.5)], engine='manifold')).volume() if False else 0
    print('  -> bore, pocket for the board, floor, underside, ends, openings and outside surface are the printed body\'s, face for face; '
          'the only outside change is the new scoop in the top edge at the power-switch end')

    # ---- clearances ----------------------------------------------------------------------------------------------------
    print('clearance checks (overlap volume, mm3; limit 0.5):')
    def clear(an, a, bn, b_, tol=0.5):
        v = overlap(a, b_)
        assert v < tol, (an, bn, v)
        return f'{bn} {v:.2f}'
    names = ('board', 'battery_plug', 'plug_a', 'plug_b', 'pigtail_a', 'pigtail_b', 'splice', 'link_cable', 'link_plug', 'flash_plug', 'cart_keepout', 'console', 'console_2mm')
    print('  lid: body ' + clear('lid', lid, 'body', body).split()[-1] + ', ' + ', '.join(clear('lid', lid, k, s[k]) for k in names) + ', ' + clear('lid', lid, 'battery', s['battery']))
    print('  body: ' + ', '.join(clear('body', body, k, s[k]) for k in names if k != 'link_cable') + ', ' + clear('body', body, 'battery', s['battery']))
    for s_, p in plugs.items():
        print(f'  plug {s_}: body ' + clear('plug', p, 'body', body).split()[-1] + ', lid ' + clear('plug', p, 'lid', lid).split()[-1] + ', ' +
              ', '.join(clear('plug', p, k, s[k]) for k in ('board', 'plug_a', 'plug_b', 'pigtail_a', 'pigtail_b', 'splice', 'link_cable', 'console_2mm')) + ', ' + clear('plug', p, 'its battery', bats[s_]))
    mb, ml = to_manifold(body), to_manifold(lid)
    g_bl = mb.min_gap(ml, 1.0)
    print(f'  smallest gap: lid to body {g_bl:.2f} mm (the two catch faces); ' + '; '.join(f'plug {s_} to body {mb.min_gap(to_manifold(p), 1.0):.2f}, to lid {ml.min_gap(to_manifold(p), 1.0):.2f}' for s_, p in plugs.items()))
    g_rest = mb.min_gap(to_manifold(lid_nt), 1.0)
    print(f'  lid without its teeth to body: {g_rest:.2f} mm everywhere (as v3: 0.15 roof on seat, 0.20 ridge in groove)')
    assert g_bl >= CATCH_GAP - 0.015 and g_rest >= 0.145

    # ---- the second latch ----------------------------------------------------------------------------------------------
    print('second latch, power-switch end (measured on the meshes):')
    win = lambda m, x0, x1, y0, y1, z0, z1: trimesh.boolean.intersection([m, box3(x0, y0, z0, x1, y1, z1)], engine='manifold')
    tooth2 = win(lid, TAB2_X[0], TAB2_X[1], Y_AX + RAMP2_YR - 0.1, Y_AX + 10, Z_AX + 10, Z_AX + _zr - 0.001)
    wall2 = win(body, POCKET2_X[0], TAB2_X[1], Y_AX + CATCH2_YR, Y_AX + 10.0, Z_AX + 11.0, Z_AX + _bb + 0.05)
    engage2 = wall2.bounds[1][2] - tooth2.bounds[0][2]
    wall_t = (10.1 - (_pw2 + POCKET_DEPTH * tan_u), 10.1 - _pw2)
    print(f'  tooth {tooth2.extents[0]:.1f} wide, hangs {Z_AX + _zr - tooth2.bounds[0][2]:.2f} below the roof; the seat is {Z_AX + _zr - wall2.bounds[1][2]:.2f} below the roof '
          f'-> catch overlap {engage2:.2f} mm, faces {CATCH_GAP:.2f} apart, leaning {UNDERCUT:.0f} deg into the load; the wall it catches on is {wall_t[0]:.2f}..{wall_t[1]:.2f} thick '
          f'(between pocket and pin channel), {POCKET2_X[1] - POCKET2_X[0]:.1f} long, joined to the end wall')
    assert engage2 >= 1.0
    for dy in (0.3, 0.6, 1.0, 1.4, 2.0):
        assert dy > 1.5 or overlap(moved(lid_t2, (0, dy, 0)), body) > 0.3, ('new tooth does not stop the lid', dy)   # (at 2.0 it is past the 1 mm wall: that is the open position)
        assert overlap(moved(lid, (0, dy, 0)), body) + overlap(moved(lid, (0, dy, 0)), plug) > 1.0
    print(f'  lid pushed 0.6 mm down the console: {overlap(moved(lid, (0, 0.6, 0)), body):.1f} mm3 of the new tooth in the body\'s wall + {overlap(moved(lid, (0, 0.6, 0)), plug):.1f} mm3 of the first tooth in the plug')
    piv1 = ((TAB_X[0] + TAB_X[1]) / 2, Y_AX + CATCH_YR, Z_AX + _zr)
    piv2 = ((TAB2_X[0] + TAB2_X[1]) / 2, Y_AX + CATCH2_YR, Z_AX + _zr)
    sw, sw31 = [], []
    for mm in (0.5, 1.0, 1.4):
        a = -np.degrees(mm / (piv1[0] - PK_X0))
        m = turned(lid, a, (0, 0, 1), piv1)
        v = overlap(m, body) + overlap(m, plug)
        m0 = turned(lid_t1, a, (0, 0, 1), piv1)
        sw.append(v); sw31.append(overlap(m0, body) + overlap(m0, plug))
        assert v > 0.5 and v > sw31[-1] + 0.4, ('power-switch end can still swing', mm, v)
    print(f'  THE v3.1 LIMIT: power-switch end swung down the console about the link-end tooth by 0.5 / 1.0 / 1.4 mm: {sw[0]:.1f} / {sw[1]:.1f} / {sw[2]:.1f} mm3 in the way '
          f'(without the new tooth: {sw31[0]:.1f} / {sw31[1]:.1f} / {sw31[2]:.1f}) -> blocked')
    sw_b = []
    for mm in (0.5, 1.0, 1.4):
        a = np.degrees(mm / (piv1[0] - piv2[0]))
        m = turned(lid, a, (0, 0, 1), piv2)
        sw_b.append(overlap(m, body) + overlap(m, plug))
        assert sw_b[-1] > 0.5
    print(f'  link end swung down about the new tooth by 0.5 / 1.0 / 1.4 mm: {sw_b[0]:.1f} / {sw_b[1]:.1f} / {sw_b[2]:.1f} mm3 in the way (first tooth in the plug) -> blocked')
    foot = (0, v3._yb, 1.3)
    tests = [('lifted 0.5 off the back', moved(lid, (0, 0, 0.5))), ('0.5 up the console', moved(lid, (0, -0.5, 0))), ('0.6 towards the link end', moved(lid, (0.6, 0, 0))),
             ('0.6 towards the switch end', moved(lid, (-0.6, 0, 0))), ('nose lifted 2 deg about the foot', turned(lid, -2.0, (1, 0, 0), foot)),
             ('foot swung out 2 deg about the nose', turned(lid, 2.0, (1, 0, 0), (0, Y_AX + YR_SEAM, Z_AX + _zr))),
             ('switch end twisted up 2 deg about the foot, link end held', turned(lid, -2.0, (1, 0, 0), foot))]
    out = []
    for nm, m in tests:
        v = overlap(m, body) + overlap(m, plug)
        assert v > 0.15, ('closed lid is free: ' + nm, v)
        out.append(f'{nm} {v:.1f}')
    print('  closed lid as a rigid part (mm3 in the way): ' + ', '.join(out))
    for nm, d in (('up the console', (0, -0.5, 0)), ('down the console', (0, 0.5, 0)), ('off the back', (0, 0, 0.5)), ('towards the console', (0, 0, -0.5)), ('further in', (-0.6, 0, 0))):
        assert overlap(moved(plug, d), body) + overlap(moved(plug, d), bats['B']) > 0.3, ('plug is free to move ' + nm)
    rot = [overlap(turned(plug, a, (1, 0, 0), (0, Y_AX, Z_AX)), body) for a in (-3.0, 3.0)]
    v_x = [overlap(moved(plug, (dx, 0, 0)), lid) for dx in (0.5, 1.0, 2.0, 4.0)]
    assert min(rot) > 0.15 and min(v_x) > 0.2
    print(f'  plug in the new body: as v3.1 (blocked every way but out; turning 3 deg cuts {rot[0]:.2f} / {rot[1]:.2f} mm3 of the slot edges; pulled out 0.5..4 mm it meets the lid\'s tooth: '
          + ' / '.join(f'{v:.1f}' for v in v_x) + ' mm3)')

    # ---- lid on / off --------------------------------------------------------------------------------------------------
    inner = ('battery_plug', 'pigtail_a', 'pigtail_b', 'board', 'splice', 'link_cable', 'console', 'console_2mm')
    steps = [(0.5, 0), (1.0, 0), (1.5, 0), (LID_TRAVEL, 0)] + [(LID_TRAVEL, t) for t in (0.5, 1.5, 4.0, 9.0, 16.0, 30.0)]
    for dy, dz in steps:
        m = moved(lid_nt, (0, dy, dz))
        for k in inner:
            clear('lid moved %g, %g' % (dy, dz), m, k, s[k])
        clear('lid moved %g, %g' % (dy, dz), m, 'body', body)                     # the body has no bead now: checked as it is
        clear('lid moved %g, %g' % (dy, dz), m, 'plug', plug)
    mo = moved(lid, (0, LID_TRAVEL, 0))
    on_body, on_plug, on_board = overlap(mo, body), overlap(mo, plug), overlap(mo, s['board'])
    print(f'  lid off / on: {LID_TRAVEL} mm down the console, then straight off the back: {len(steps)} steps clear of body (as it is, no bead to set aside), plug, board, USB plug, wires, '
          f'console on 2 and 3 mm velcro, teeth aside. With the teeth at the open position: first tooth {on_plug:.1f} mm3 in the plug\'s block, new tooth {on_body:.1f} mm3 in the seat '
          f'(and {on_board:.1f} mm3 in the board stand-in) = both tongues are sprung up until they drop in.')
    # one at a time: link-end tongue lifted, swing that end 2 mm down about the new tooth; then the new tongue
    a2 = np.degrees(LID_TRAVEL / (piv1[0] - piv2[0]))
    part = []
    for f in (0.25, 0.5, 0.75, 1.0):
        m = turned(lid_nt, a2 * f, (0, 0, 1), piv2)
        part.append(overlap(m, body) + overlap(m, plug) + sum(overlap(m, s[k]) for k in ('board', 'battery_plug', 'pigtail_a', 'pigtail_b', 'splice')))
    one_hand = max(part) < 0.5
    print(f'  one tongue at a time: link-end tongue lifted and that end swung {LID_TRAVEL} mm down about the new tooth, in 4 steps: ' + ' / '.join(f'{v:.2f}' for v in part) +
          ' mm3 in the way -> ' + ('free: it can be opened with one thumbnail, link end first, then the switch end' if one_hand else 'NOT free as a rigid part: lift both tongues together'))

    # ---- beams -----------------------------------------------------------------------------------------------------------
    w2 = TAB2_X[1] - TAB2_X[0]
    a = TAB2_YR[1] - (CATCH2_YR - 0.3)
    bm = N.beam(TAB2_L, a, w2, TAB_T, engage2 + 0.1)
    bm1 = N.beam(TAB_YR[1] - TAB_YR[0], TAB_YR[1] - (CATCH_YR - 0.3), TAB_X[1] - TAB_X[0], TAB_T, 1.25)
    print('second tongue (PETG, E 2.0 GPa; lid printed roof-up, so it lies flat with its layers along it):')
    print(f'  {w2:.1f} wide x {TAB_T} thick x {TAB2_L:.1f} long (first: {TAB_X[1] - TAB_X[0]:.1f} wide, same length and thickness), tooth {a:.1f} from the root. '
          f'To clear the catch the tooth rises {engage2 + 0.1:.2f} mm = {bm["tip"]:.2f} at the tip: {bm["F_tip"]:.1f} N under a thumbnail (first tongue {bm1["F_tip"]:.1f} N), root strain {bm["strain"]:.1%} (limit 4 %)')
    assert bm['strain'] < 0.04
    P = bm['k_tooth'] * engage2
    ramp = np.arctan(TOOTH_H / (CATCH_YR + TOOTH_H * tan_u - 0.3 - RAMP_YR))
    ins = [P * (mu + np.tan(ramp)) / (1 - mu * np.tan(ramp)) for mu in N.MU]
    print(f'  closing: the tooth\'s {np.degrees(ramp):.0f} deg ramp rides up the edge of the seat as the lid is slid home: {P:.1f} N at the tooth, {ins[0]:.0f}..{ins[1]:.0f} N of push at the peak, then it drops in. '
          f'(The first latch adds {N.MU[0] * 7.1:.1f}..{N.MU[1] * 7.1:.1f} N; the bead that had to be climbed is gone.)')
    arm = TAB_T / 2 + engage2 / 2 + (_zr - _bb)
    lift_per_N = 1.5 * arm / a
    tw = w2 - 0.2
    shear_tooth = tw * (CATCH_YR - RAMP_YR) * 15.0
    tens = w2 * TAB_T * 35.0
    wall_shear = (POCKET2_X[1] - POCKET2_X[0]) * wall_t[0] * 30.0                    # the body's catch wall, sheared along its root, in the plane of its layers
    wall_bend = 30.0 * (POCKET2_X[1] - POCKET2_X[0]) * wall_t[0] ** 2 / 6 / (engage2 / 2 + (POCKET_DEPTH - engage2))   # as a free-standing wall (it is also tied to the end wall)
    weakest = min(shear_tooth, tens, wall_shear, wall_bend)
    print(f'  holding: a pull F tries to lift the tooth with {lift_per_N:.2f} F, the {UNDERCUT:.0f} deg lean pulls it down with {tan_u:.2f} F, friction adds 0.2..0.4 F -> it cannot cam out '
          f'(needs friction above {max(lift_per_N - tan_u, 0):.2f}). Breaks first: tooth sheared off the tongue (layer bond 15 MPa x {tw * (CATCH_YR - RAMP_YR):.1f} mm2) {shear_tooth:.0f} N; tongue in tension {tens:.0f} N; '
          f'body\'s catch wall sheared off {wall_shear:.0f} N, or bent over as a free-standing wall (in-plane, 30 MPa) {wall_bend:.0f} N. '
          f'This latch: about {weakest * 0.5:.0f} N for certain, {weakest:.0f} N nominal; with the first latch (42 / 84 N) the lid needs roughly {weakest * 0.5 + 42:.0f}..{weakest + 84:.0f} N down the console to break out.')

    # ---- walls, print, handedness, outside ---------------------------------------------------------------------------------
    print('wall thickness (rays straight through the material):')
    zt = Z_AX + ZR_TOP
    extra_l = [(TAB_X[0] - 1, TAB_X[1] + 1, Y_AX + N.NOTCH_YR0 - 0.2, Y_AX + TAB_YR[1] + 0.3, Z_AX + 11, zt + 0.1, 0.25, 'first latch: tooth tip, tongue (1.3), roof beside the slots'),
               (TAB2_X[0] - 0.1, TAB2_X[1] + 1.2, Y_AX + TAB2_YR[0] - 0.2, Y_AX + TAB2_YR[1] + 0.3, Z_AX + 11, zt + 0.1, 0.25, 'second latch: tooth tip, tongue (1.3), 0.5 land between its slot and the P')]
    extra_b = [(PK_X0 - 0.1, SCOOP2[1] + 2, Y_AX + 4.2, Y_AX + 10.2, Z_AX + 11.0, zt + 0.1, 0.8, 'catch wall between the new pocket and the pin channel')]
    for nm, m, allow in (('body', body, extra_b + v3.thin_ok()), ('lid', lid, extra_l + v3.thin_ok())):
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
    # tube wall left under the pocket and the scoop
    man = to_manifold(body)
    tw_min = 9.9
    for x in np.linspace(POCKET2_X[0] + 0.2, SCOOP2[1] - 0.5, 12):
        for ang in np.radians(np.arange(20, 75, 2.5)):
            d = np.array([0, np.sin(ang), np.cos(ang)])
            p0 = np.array([x, Y_AX, Z_AX]) + d * (v3.R_BORE + v3.BORE_EASE / 2 + 0.02)
            h = man.ray_cast(tuple(p0), tuple(p0 + d * 8))
            if h:
                tw_min = min(tw_min, h[0].distance * 8 + (v3.BORE_EASE / 2 + 0.02 if x > v3.BAT_X0 + v3.GRIP else 0.02))
    print(f'  bar wall left between the bore and the new pocket / scoop: {tw_min:.2f} mm at its thinnest (v3\'s wall is {v3.WALL})')
    assert tw_min >= 1.2
    print('print check (0.2 mm layers, 0.4 mm overhang allowed per layer):')
    PR = {}
    for nm, m, R in (('body, bore vertical on its power-switch end', body, R_BODY), ('body v3 (printed), same way', body_v3, R_BODY), ('lid, as exported', lid, R_LID)):
        pm, _ = to_bed(m, R)
        r = v3.print_check(pm)
        PR[nm] = r
        print(f'  {nm}: first layer {r["first"]:.0f} mm2; unsupported {r["unsup"]:.0f} mm2, bridges {r["bridge"]:.0f} (longest {r["span"]:.1f} mm), cantilever {r["cant"]:.0f} mm2 '
              f'(worst layer {r["worst"][0]:.0f} mm2 at {r["worst"][1]:.1f} mm)' + ('  -> SUPPORTS' if r['worst'][0] > 20 else '  -> no supports'))
    kb, k0 = PR['body, bore vertical on its power-switch end'], PR['body v3 (printed), same way']
    assert kb['worst'][0] <= 20.0 and kb['cant'] <= k0['cant'] + 0.5, 'the new body needs support'
    print(f'  -> the new cuts add {kb["unsup"] - k0["unsup"]:+.0f} mm2 of unsupported area to the body. Pocket: floor, catch wall and back wall are upright as printed; its start is the end wall (prints first); '
          'its end is a 45 deg slope. Scoop: starts on the end wall, ends in a 45 deg slope like v3\'s two notches. No bridge, no overhang past 45 deg.')
    raw = trimesh.load(os.path.join(OUT, 'backpack32-lid.stl'))
    mir = trimesh.Trimesh(raw.vertices * [-1, 1, 1], raw.faces[:, ::-1], process=False)
    ok_raw, ok_mir = v3.text_reads(raw), v3.text_reads(mir)
    print(f'handedness: "{v3.TEXT}" on the new lid STL reads {ok_raw:.0%} from outside, {ok_mir:.0%} mirrored; body and lid use v3\'s rotations and frame unchanged')
    assert ok_raw > 0.99 and ok_mir < 0.9
    usb = np.array([v3.X0 + 0.9, Y_AX + v3.USB_YR, Z_AX]); pk = np.array([PK_X0 + 1.0, Y_AX + CATCH2_YR - 0.4, Z_AX + _bb - 0.5])
    assert not v3.inside(man, usb) and not v3.inside(man, pk) and v3.inside(man, pk * [-1, 1, 1]), 'new pocket is not at the USB (power-switch) end'
    print('  new pocket is at the end with the ESP32 USB opening (-x = power-switch side), not at the mirrored spot: OK')
    old, new = union([body_v3, lid_v3]), union([body, lid, plug])
    hull_old = union([outer, v3.fin_solid()])
    stick = new.volume - overlap(new, hull_old)
    print(f'outside shape: v3 {old.extents.round(2)} mm, v3.2 {new.extents.round(2)} mm; material outside the v3 outer surface: {stick:.2f} mm3')
    assert np.allclose(old.bounds, new.bounds, atol=0.02) and stick < 1.0

    if os.environ.get('NOIMG'):
        sys.exit()
    import backpack_v3_2_images as im
    im.render(sys.modules['__main__'], body, lid, plug, s, bats['B'], engage2)
