"""Pictures for backpack v3.1 (new lid latch + battery plug). Called from backpack_v3_1.py; uses the renderer in backpack_v3_images.py."""
import numpy as np
import trimesh
from PIL import Image, ImageDraw
import backpack_v3_images as im3
from backpack_v3_images import (Cam, picture, header, note, save, font, phys, pp, moved, fill_rings, section_x, canvas,
                                W, H, INK, INK2, C_BODY, C_LID, C_BATT, C_CAP, C_PLUG, C_METAL)

C_PART = (240, 170, 40)                                    # the new plug
C_CUT = (255, 255, 255)


def battery_items(N, size, d=(0, 0, 0)):
    """Battery with the assumed tapered top, green with a dark cap."""
    M = N.v3
    b = moved(M.tube(M.BAT_X0, M.BAT_X1 - N.TAPER_L, M.BATTERY_D / 2), d)
    xs = np.linspace(M.BAT_X1 - N.TAPER_L, M.BAT_X1, 10)
    c = moved(N.revolve_x([(xs[0], 0.0)] + [(x, float(N.battery_radius(x, N.TOP_D[size]))) for x in xs] + [(xs[-1], 0.0)]), d)
    return [(b, C_BATT, 0.25), (c, C_CAP, 0.2)]


def sprung(N, lid, lift, dy=0.0):
    """Copy of the lid, moved dy down the console, with the latch tongue bent up `lift` at the tooth (cantilever shape)."""
    M = N.v3
    m = lid.copy(); m.apply_translation((0, dy, 0))
    v = m.vertices.copy()
    root, tip = M.Y_AX + N.TAB_YR[1] + dy, M.Y_AX + N.TAB_YR[0] + dy
    sel = (v[:, 0] > N.TAB_X[0] - 0.02) & (v[:, 0] < N.TAB_X[1] + 0.02) & (v[:, 1] < root) & (v[:, 1] > tip - 0.05) & (v[:, 2] > M.Z_AX + 11)
    t = (root - v[sel, 1]) / (root - tip)
    a = (root - (M.Y_AX + N.CATCH_YR + dy)) / (root - tip)
    v[sel, 2] += lift * (1.5 * t ** 2 - 0.5 * t ** 3) / (1.5 * a ** 2 - 0.5 * a ** 3)
    return trimesh.Trimesh(v, m.faces, process=False)


def render(N, body, lid, plugs, s, bats):
    M = N.v3
    plug = plugs['B']
    P = lambda lst: [(phys(m), c, sh) for m, c, sh in lst]
    zt = M.Z_AX + M.ZR_TOP
    tabc = ((N.TAB_X[0] + N.TAB_X[1]) / 2, M.Y_AX + 16, zt)

    # 1. closed, from the link end: the latch you see -----------------------------------------------------------
    sc = [(body, C_BODY, 0.18), (lid, C_LID, 0.22), (plug, C_PART, 0.2)]
    pts = np.vstack([pp(m.vertices) for m, _, _ in sc])
    cam = Cam((-0.55, 0.45, -0.70)).fit(pts, (60, 300, W - 60, H - 260))
    img = picture(cam, P(sc))
    dr = header(img, 'v3.1: a latch you can see', ['New lid and a plug for the battery bore. The printed body is not changed.',
                                                    'Orange = plug. It closes the bore and carries the catch for the lid.'])
    note(dr, (70, 300), 'latch tongue in the roof\n(lift its tip to open)', lead=cam.d(tabc))
    note(dr, (640, 255), 'thumbnail notch', lead=cam.d((tabc[0], M.Y_AX + 9, zt - 1)), f=font(26))
    note(dr, (790, 620), 'plug: disc in the bore\nmouth, flush with the end.\nThe battery cannot\nslide out', lead=cam.d((M.XE, M.Y_AX - 6, M.Z_AX - 3)))
    note(dr, (760, 1010), 'hole to pull the plug', lead=cam.d((M.XE, M.Y_AX, M.Z_AX)), f=font(26))
    note(dr, (60, 1290), 'outside shape, grip, fin, text, underside: as v3.\nNothing sticks out past the end of the pack.', box=True)
    save(img, 'backpack31-closed.png')

    # 2. section through the latch --------------------------------------------------------------------------------
    img = canvas()
    xcut = (N.TAB_X[0] + N.TAB_X[1]) / 2
    dr = header(img, 'Cut through the latch', [f'At x = {xcut:.1f} (link end), looking along the battery. Lid red, plug orange, body grey.',
                                               'Top: closed. Bottom: lid 2 mm down the console, tongue sprung up, ready to lift off.'])
    lid_open = sprung(N, lid, N.BLOCK_ZR[1] - (N._zr - N.TOOTH_H) + 0.03, M.LID_TRAVEL)
    bat = bats['B']

    def panel(top, lidm, sprung):
        scl = 44.0
        y0, z1 = M.Y_AX + 2.5, zt + 2.2
        T = lambda p: (60 + (p[0] - y0) * scl, top + (z1 - p[1]) * scl)
        rb, rl, rp, rt = section_x(M, [body, lidm, plug, bat], xcut)
        fill_rings(img, rt, C_BATT, T)
        fill_rings(img, rb, (150, 153, 162), T)
        fill_rings(img, rp, C_PART, T)
        fill_rings(img, rl, C_LID, T)
        return T, ImageDraw.Draw(img)

    T, dr = panel(215, lid, False)
    note(dr, (640, 500), f'tooth {N.TOOTH_H} mm deep,\n{N.blk_engage:.2f} mm behind the\nplug\'s catch wall', lead=T((M.Y_AX + N.CATCH_YR + 0.05, M.Z_AX + N._zr - 0.75)))
    note(dr, (60, 520), 'battery\n(tapered top,\nassumed)', lead=T((M.Y_AX + 4, M.Z_AX + 6)), f=font(25))
    note(dr, (330, 540), 'thumbnail notch:\nnail goes under\nthe tongue\'s tip', lead=T((M.Y_AX + N.TAB_YR[0] - 0.4, M.Z_AX + N._zr - 0.5)), f=font(25))
    note(dr, (690, 215), 'tongue: 10.9 long, 1.3 thick,\nflat = layers along it', lead=T((M.Y_AX + 17, zt - 0.6)), f=font(25))
    note(dr, (760, 700), f'catch leans {N.UNDERCUT:.0f} deg:\na pull draws the tooth down', f=font(25))
    T, dr = panel(880, lid_open, True)
    note(dr, (640, 1190), 'open position: the tooth\nrides on the block; push the\nlid up the console and it drops in', lead=T((M.Y_AX + N.CATCH_YR + 2.0, M.Z_AX + N.BLOCK_ZR[1] + 0.2)), f=font(25))
    note(dr, (60, 1320), 'body\'s seat and bar', lead=T((M.Y_AX + 8.5, M.Z_AX + 12.2)), f=font(25))
    save(img, 'backpack31-latch-section.png')

    # 3. lid alone, from inside (turned over so the light falls into it) ---------------------------------------------
    Rm = trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0))
    lp = phys(lid); lp.apply_transform(Rm)
    F = lambda q: tuple(cam.xy(pp(q) @ Rm[:3, :3].T)[0])
    cam = Cam((0.50, 0.55, -0.67)).fit(lp.vertices, (60, 300, W - 60, H - 260))
    img = picture(cam, [(lp, C_LID, 0.22)])
    dr = header(img, 'The new lid from inside', ['Turned over, seen from the bar side.', 'Only the latch is new; the end wall over the plug bay moved to the plug.'])
    note(dr, (60, 1240), 'tooth under the tongue:\nramp towards the bar,\nupright catch face behind it', lead=F((tabc[0], M.Y_AX + N.CATCH_YR - 0.4, M.Z_AX + N._zr - 1.0)))
    note(dr, (640, 300), 'ridge at the foot: slides into the\ngroove in the body\'s curb (as v3)', lead=F((-20, M._yl - 1.0, 1.3)))
    note(dr, (760, 1240), 'fin over the USB plug', lead=F((M.FIN_X0 + 6, M.Y_AX + 40, M.Z_AX + M.SOCK_ZR[1])), f=font(26))
    note(dr, (60, 300), 'thumbnail notch and the\ntwo slots beside the tongue', lead=F((tabc[0], M.Y_AX + 9, zt - 0.5)), f=font(26))
    save(img, 'backpack31-lid-inside.png')

    # 4. exploded -----------------------------------------------------------------------------------------------------
    dl, dpg, dbt = (0, 0, 46), (30, 0, 0), (0, 0, 0)
    ex = [(body, C_BODY, 0.18), (moved(lid, dl), C_LID, 0.22), (moved(plug, dpg), C_PART, 0.2)] + battery_items(N, 'B', (9, 0, 0)) + im3.plug_meshes(M, (9, 0, 0))
    pts = np.vstack([pp(m.vertices) for m, _, _ in ex])
    cam = Cam((-0.62, 0.42, -0.66)).fit(pts, (60, 300, W - 60, H - 200))
    img = picture(cam, P(ex))
    dr = header(img, 'How it goes together', ['1 battery in, USB plug in.  2 plug into the bore.  3 lid on, slide, click.', 'To open: lift the tongue, slide the lid 2 mm down, lift it off, pull the plug.'])
    note(dr, (60, 290), 'LID (reprint)', lead=cam.d((0, M.Y_AX + 15, zt + dl[2])), f=font(28, True))
    note(dr, (820, 1080), 'PLUG (new, 3 sizes)\ncollar fits the battery\'s\nnarrow top', lead=cam.d((M.XE + dpg[0], M.Y_AX - 4, M.Z_AX + 6)), f=font(28, True))
    note(dr, (700, 300), 'block with the catch pocket:\nends up under the tongue', lead=cam.d((N.BLOCK_X0 + 4 + dpg[0], M.Y_AX + 12.5, M.Z_AX + 13)), f=font(26))
    note(dr, (40, 1180), 'BODY: the one already printed', lead=cam.d((M.X0 + 6, M.Y_AX + 22, 3)), f=font(28, True))
    note(dr, (430, 1330), 'bridge through the open end of the\nplug slot; a lug on the other edge\nstops the plug turning', lead=cam.d((M.XE + dpg[0] - 0.7, M.Y_AX + 13.2, M.Z_AX + 5.4)), f=font(25))
    save(img, 'backpack31-exploded.png')

    # 5. plug in place, lid off + the three sizes ---------------------------------------------------------------------
    half = trimesh.boolean.intersection([body, M.box3(6, -50, -50, 60, 200, 60)], engine='manifold')
    sc = [(half, C_BODY, 0.18), (plug, C_PART, 0.2), (M.tube(6, M.BAT_X1 - N.TAPER_L, M.BATTERY_D / 2), C_BATT, 0.25)] + battery_items(N, 'B')[1:] + im3.plug_meshes(M)
    box_ = np.array([[x, y, z] for x in (8, M.XE + 2) for y in (M.Y_AX - 15, M.Y_AX + 30) for z in (-3, zt + 1)])
    cam = Cam((-0.66, 0.36, -0.66)).fit(pp(box_), (120, 270, W - 120, 960))
    img = picture(cam, P(sc))
    dr = header(img, 'Battery plug in place (lid off)', ['Disc in front of the battery\'s top end, collar round its taper,', 'notch for the USB-C plug. The lid\'s tooth holds it in.'])
    note(dr, (60, 250), 'catch pocket\nfor the lid', lead=cam.d((35.7, M.Y_AX + 11.5, M.Z_AX + N.BLOCK_ZR[1])), f=font(26))
    note(dr, (820, 250), 'wall that closes\nthe pocket\'s end', lead=cam.d((M.XE, M.Y_AX + 19, M.Z_AX + 10)), f=font(26))
    note(dr, (840, 640), 'USB-C plug:\nclear either\nway round', lead=cam.d((M.PORT_X, M.Y_AX + 22, M.Z_AX)), f=font(26))
    # the three sizes, seen from the battery side
    x0 = 60
    for k, (sz, p) in enumerate(plugs.items()):
        cm = Cam((0.62, 0.30, -0.72)).fit(pp(p.vertices), (x0 + k * 370, 1010, x0 + k * 370 + 340, 1380))
        sub = picture(cm, P([(p, C_PART, 0.2)]), bg=im3.PAPER)
        bx = (x0 + k * 370, 1010, x0 + k * 370 + 340, 1380)
        img.paste(sub.crop(bx), bx[:2])
    dr = ImageDraw.Draw(img)
    for k, sz in enumerate(plugs):
        dr.text((x0 + k * 370 + 10, 1390), f'{sz}: {"ABC".index(sz) + 1} dimple{"s" if sz != "A" else ""}, top up to {N.TOP_D[sz]:.1f} mm', fill=INK, font=font(23))
    dr.text((60, 1440), 'Try A first (thickest collar). If it will not go fully in, B, then C.', fill=INK2, font=font(26))
    save(img, 'backpack31-plug.png')
