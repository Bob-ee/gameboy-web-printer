"""Pictures for backpack v3.2 (second latch at the power-switch end). Called from backpack_v3_2.py."""
import numpy as np
import trimesh
from PIL import ImageDraw
import backpack_v3_images as im3
from backpack_v3_images import Cam, picture, header, note, save, font, phys, pp, fill_rings, section_x, canvas, W, H, C_BODY, C_LID, C_BATT
from backpack_v3_1_images import C_PART


def render(V, body, lid, plug, s, bat, engage2):
    M, N = V.v3, V.N
    P = lambda lst: [(phys(m), c, sh) for m, c, sh in lst]
    zt = M.Z_AX + M.ZR_TOP
    x2 = (V.TAB2_X[0] + V.TAB2_X[1]) / 2
    x1 = (N.TAB_X[0] + N.TAB_X[1]) / 2

    # 1. closed, from the power-switch end ------------------------------------------------------------------------
    sc = [(body, C_BODY, 0.18), (lid, C_LID, 0.22), (plug, C_PART, 0.2)]
    pts = np.vstack([pp(m.vertices) for m, _, _ in sc])
    cam = Cam((0.55, 0.45, -0.70)).fit(pts, (60, 300, W - 60, H - 260))
    img = picture(cam, P(sc))
    dr = header(img, 'v3.2: a latch at each end', ['New body, new lid, same plug. Seen from the power-switch side.',
                                                    'Each end of the lid is now held by a tooth behind an upright wall.'])
    note(dr, (60, 300), 'NEW: second tongue, along\nthe lid\'s power-switch edge', lead=cam.d((x2, M.Y_AX + 13, zt)))
    note(dr, (560, 250), 'NEW: thumbnail scoop in the\nbody, in front of its tip', lead=cam.d((-35.0, M.Y_AX + 5.6, zt - 0.9)), f=font(26))
    note(dr, (800, 560), 'first tongue (v3.1):\ncatches on the plug', lead=cam.d((x1, M.Y_AX + 16, zt)), f=font(26))
    note(dr, (60, 1270), 'To open: a thumbnail under each tongue tip, lift both,\npull the lid 2 mm down the console, lift it off.', box=True)
    save(img, 'backpack32-closed.png')

    # 2. section through the second latch ---------------------------------------------------------------------------
    img = canvas()
    dr = header(img, 'Cut through the second latch', [f'At x = {x2:.1f} (power-switch end), looking along the battery. Lid red, body grey.',
                                                      'Top: closed. Bottom: lid 2 mm down the console, tongue sprung up on the seat.'])
    lid_open = V.sprung2(lid, V._bb - (V._zr - V.TOOTH_H) + 0.03, M.LID_TRAVEL)
    board = s['board']

    def panel(top, lidm):
        scl = 46.0
        y0, z1 = M.Y_AX + 0.5, zt + 2.0
        T = lambda p: (40 + (p[0] - y0) * scl, top + (z1 - p[1]) * scl)
        rb, rl, rt, rbd = section_x(M, [body, lidm, bat, board], x2)
        fill_rings(img, rt, C_BATT, T)
        fill_rings(img, rbd, (30, 90, 160), T)
        fill_rings(img, rb, (150, 153, 162), T)
        fill_rings(img, rl, C_LID, T)
        return T, ImageDraw.Draw(img)

    T, dr = panel(215, lid)
    note(dr, (560, 520), f'tooth {V.TOOTH_H} mm deep, {engage2:.2f} mm\nbehind the catch wall; both\nfaces lean {V.UNDERCUT:.0f} deg into the load', lead=T((M.Y_AX + V.CATCH2_YR + 0.05, M.Z_AX + V._zr - 0.7)))
    note(dr, (40, 560), 'thumbnail scoop:\nthe nail runs down it\nunder the tongue\'s tip', lead=T((M.Y_AX + 5.3, M.Z_AX + 13.5)), f=font(25))
    note(dr, (700, 215), 'tongue: 10.9 long, 1.3 thick,\n2.3 wide, flat = layers along it', lead=T((M.Y_AX + 14, zt - 0.6)), f=font(25))
    note(dr, (640, 730), 'catch wall: part of the body\'s seat,\n1.9 thick, tied to the end wall', lead=T((M.Y_AX + 9.2, M.Z_AX + 12.4)), f=font(25))
    T, dr = panel(880, lid_open)
    note(dr, (600, 1200), 'open position: the tooth sits on\nthe seat; slide the lid up the\nconsole and it drops in', lead=T((M.Y_AX + V.CATCH2_YR + 2.05, M.Z_AX + V._bb + 0.1)), f=font(25))
    note(dr, (40, 1330), 'bar wall under the pocket: 1.3 mm or more', lead=T((M.Y_AX + 7.3, M.Z_AX + 11.2)), f=font(25))
    save(img, 'backpack32-latch2-section.png')

    # 3. lid from inside, turned over --------------------------------------------------------------------------------
    Rm = trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0))
    lp = phys(lid); lp.apply_transform(Rm)
    cam = Cam((-0.50, 0.55, -0.67)).fit(lp.vertices, (60, 300, W - 60, H - 260))
    F = lambda q: tuple(cam.xy(pp(q) @ Rm[:3, :3].T)[0])
    img = picture(cam, [(lp, C_LID, 0.22)])
    dr = header(img, 'The v3.2 lid from inside', ['Turned over, seen from the bar side, power-switch end nearest.', 'Two teeth now, one under each tongue. No groove for the bead any more.'])
    note(dr, (60, 300), 'NEW tooth, under the tongue\nalong the power-switch edge;\nits tip stands 1 mm past the edge', lead=F((x2, M.Y_AX + V.CATCH2_YR - 0.4, M.Z_AX + V._zr - 1.0)))
    note(dr, (700, 300), 'first tooth (v3.1)', lead=F((x1, M.Y_AX + N.CATCH_YR - 0.4, M.Z_AX + N._zr - 1.0)), f=font(26))
    note(dr, (60, 1250), 'ridge at the foot: as v3', lead=F((-20, M._yl - 1.0, 1.3)), f=font(26))
    note(dr, (640, 1250), 'underside of the roof: plain now\n(prints on support; nothing to fit)', lead=F((0, M.Y_AX + 9.0, M.Z_AX + V._zr)), f=font(26))
    save(img, 'backpack32-lid-inside.png')

    # 4. the body's new cuts -------------------------------------------------------------------------------------------
    half = trimesh.boolean.intersection([body, M.box3(-60, -50, -50, -18, 200, 60)], engine='manifold')
    bx = np.array([[x, y, z] for x in (M.X0, -18) for y in (M.Y_AX - 14, M.Y_AX + 27) for z in (-3, zt + 1)])
    cam = Cam((-0.55, 0.45, -0.70)).fit(pp(bx), (80, 300, W - 80, H - 300))
    img = picture(cam, P([(half, C_BODY, 0.18)]))
    dr = header(img, 'The new body: what was cut', ['Power-switch end of the body (cut off at x = -18), lid off.', 'Everything else is the body you printed. All new faces print upright or at 45 degrees.'])
    note(dr, (60, 300), 'catch pocket next to the end wall;\nits far wall is the catch', lead=cam.d((V.POCKET2_X[0] + 1.3, M.Y_AX + V.CATCH2_YR - 0.6, M.Z_AX + V._bb - 1.0)))
    note(dr, (700, 330), 'thumbnail scoop,\n45 deg at the end\nthat prints last', lead=cam.d((-33.0, M.Y_AX + 5.8, M.Z_AX + 13.2)), f=font(26))
    note(dr, (640, 1260), 'seat is flat now: the 0.55 mm\nbead is gone', lead=cam.d((-25.0, M.Y_AX + 9.0, M.Z_AX + V._bb)), f=font(26))
    save(img, 'backpack32-body-cuts.png')
