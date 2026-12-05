"""Pictures for backpack v4. Run after backpack_v4.py (cad run) and backpack_v4_check.py:  ../.venv/bin/python backpack_v4_images.py
Uses the design-frame meshes the checker builds (body with the scan-contoured underside) and v3's little renderer."""
import numpy as np
import trimesh
from PIL import ImageDraw
import backpack_v4_check as C
from backpack_v4_params import *
import backpack_v3_images as im3
from backpack_v3_images import Cam, picture, header, note, save, font, phys, pp, fill_rings, section_x, section_y, canvas, W, H, C_BODY, C_LID, C_BATT, C_PCB

M = C.v3
C_COVER, C_PLUG, C_CABLE, C_POST = (222, 150, 40), (40, 42, 48), (70, 72, 80), (150, 153, 162)


def main():
    raw, body, lid, covers = C.build()
    s = C.standins()
    cover = C.place_cover(covers[COVER_NOM], COVER_NOM)
    P = lambda lst: [(phys(m), c, sh) for m, c, sh in lst]
    cons = im3.console_meshes(M)
    zt = Z_AX + ROOF_V1
    cab_out = [(s['cable: link loop (outside)'], C_CABLE, 0.2), (s['cable: top loop (outside)'], C_CABLE, 0.2)]
    inner = [(s['battery'], C_BATT, 0.15), (s['board'], C_PCB, 0.15), (s['board_plug'], C_PLUG, 0.15), (s['battery_plug'], C_PLUG, 0.15)]
    pack = [(body, C_BODY, 0.18), (lid, C_LID, 0.22), (cover, C_COVER, 0.2)]
    frame = np.array([[x, y, z] for x in (-44, 58) for y in (-16, 96) for z in (-6, 38)])

    # 1. closed, on the console, from the back ---------------------------------------------------------------------
    cam = Cam((0.42, 0.50, -0.76)).fit(pp(frame), (40, 280, W - 40, H - 240))
    img = picture(cam, cons + P(pack + inner + cab_out))
    dr = header(img, 'v4 closed, from the back', ['Power-switch end nearest. Lid red, body grey, battery end cover orange.',
                                                 'The cable leaves the battery up the console and comes back over the bar.'])
    note(dr, (50, 290), 'battery end cover: bayonet,\nholds itself, lid not involved', lead=cam.d((X0, Y_AX, Z_AX)))
    note(dr, (640, 300), 'latch tab in the roof edge,\nwindow over a post', lead=cam.d((22, Y_AX - 7, zt)))
    note(dr, (700, 1180), 'battery USB plug and loop:\noutside a cartridge\'s width', lead=cam.d((PORT_X, 12, Z_AX)), f=font(26))
    note(dr, (50, 1290), f'{lid.bounds[1][0] - lid.bounds[0][0]:.1f} x {body.bounds[1][1] - body.bounds[0][1]:.1f} mm, {zt:.1f} mm above the velcro face. The roof is {zt - 29.3:.1f} mm higher than v3.2:\nthat space holds {130} mm of spare cable.', box=True, f=font(26))
    save(img, 'backpack4-closed-back.png')

    # 2. closed, from the link-port side -----------------------------------------------------------------------------
    cam = Cam((-0.62, 0.42, -0.66)).fit(pp(frame), (40, 280, W - 40, H - 240))
    img = picture(cam, cons + P(pack + inner + cab_out + [(s['link_cable'], (120, 120, 128), 0.2)]))
    dr = header(img, 'v4 closed, from the link-port side', ['The board\'s USB plug sits inside the open link end; the cable turns',
                                                           'round outside it (10 mm radius) and goes into the lid.'])
    note(dr, (50, 290), 'cable to the battery:\nup the console, loop, plug', lead=cam.d((PORT_X, 0, Z_AX + 12)))
    note(dr, (660, 330), 'PARTY PRINT on the roof\n(printed on the bed)', lead=cam.d((0, Y_AX + 13, zt)), f=font(26))
    note(dr, (640, 1150), 'link end is open: board and\nwires slide in from here', lead=cam.d((XE, Y_AX + 18, 10)), f=font(26))
    note(dr, (50, 1260), 'small loop outside the link end: 31 mm of cable,\nreaches 10 mm past the pack', lead=cam.d((52, Y_AX + 15, 24)), f=font(26))
    save(img, 'backpack4-closed-link.png')

    # 3. cable route, lid off -----------------------------------------------------------------------------------------
    cam = Cam((-0.30, 0.38, -0.87)).fit(pp(frame), (40, 280, W - 40, H - 240))
    img = picture(cam, cons + P([(body, C_BODY, 0.18), (cover, C_COVER, 0.2)] + inner + [(s['cable'], C_CABLE, 0.2), (s['link_cable'], (120, 120, 128), 0.2)]))
    dr = header(img, 'Cable route, lid off', ['One ordinary 305 mm USB-C cable, uncut: 229 mm of it bends.',
                                             '131 mm lies in a hairpin on the bar under the lid, 98 mm is outside in two loops.'])
    note(dr, (50, 290), 'battery port faces up the\nconsole; plug in a slot\nopen at the link end', lead=cam.d((PORT_X, Y_AX - 14, Z_AX)), f=font(26))
    note(dr, (620, 300), 'hairpin on the deck: its end moves\nto take up a longer or shorter cable\n(room for 44 mm more)', lead=cam.d((s['cable_apex'] - 8, Y_AX + 6, Z_AX + 16)), f=font(26))
    note(dr, (640, 1170), 'ESP32 turned end for end:\nUSB towards the link end', lead=cam.d((30, Y_AX + USB_YR, Z_AX)), f=font(26))
    note(dr, (50, 1250), 'top rail (dovetail), post and\nthumbnail scoop at its end', lead=cam.d((10, Y_AX + RAIL_C, Z_AX + RAIL_TOP_V)), f=font(26))
    save(img, 'backpack4-cable-route.png')

    # 4. section through the lid's two rails and along the latch -------------------------------------------------------
    img = canvas()
    dr = header(img, 'How the lid is held', ['Top: cut across the pack at x = -10, looking along the battery. Lid red, body grey.',
                                            'Bottom: cut along the top rail through the latch (link end to the right).'])
    scl = 16.5
    T = lambda p: (230 + (p[0] - (Y_AX - 16)) * scl, 225 + (zt + 2 - p[1]) * scl)
    rb, rl, rt, rbd, rc = section_x(M, [body, lid, s['battery'], s['board'], s['cable']], -10.0)
    fill_rings(img, rt, C_BATT, T); fill_rings(img, rbd, C_PCB, T); fill_rings(img, rc, C_CABLE, T)
    fill_rings(img, rb, C_POST, T); fill_rings(img, rl, C_LID, T)
    dr = ImageDraw.Draw(img)
    note(dr, (40, 240), 'top rail: 45 deg dovetail,\n1.95 mm under each jaw.\nStops the roof lifting', lead=T((Y_AX + RAIL_C - 3.2, Z_AX + 17.2)), f=font(24))
    note(dr, (770, 250), 'cable space, 4.9 mm high', lead=T((Y_AX + 6, Z_AX + 17)), f=font(24))
    note(dr, (800, 560), 'foot: toe 1.6 mm under a\n45 deg rail, curb outside it.\nStops the wall swinging out', lead=T((Y_AX + 24.6, 2.6)), f=font(24))
    note(dr, (40, 560), 'the lid can only\nslide along\nthe battery', f=font(24))
    scl2 = 26.0
    y_cut = Y_AX - 7.0
    T2 = lambda p: (60 + (p[0] - (-8)) * scl2, 1090 + (zt + 2 - p[1]) * scl2)
    clip = M.box3(-9, -50, Z_AX + 9, 34, 200, zt + 3)
    cb, cl = [trimesh.boolean.intersection([m, clip], engine='manifold') for m in (body, lid)]
    rb, rl = section_y(M, [cb, cl], y_cut)
    fill_rings(img, rb, C_POST, T2); fill_rings(img, rl, C_LID, T2)
    dr = ImageDraw.Draw(img)
    note(dr, (40, 960), 'closing stop: the lid\'s jaws end\non a 45 deg step of the rail', lead=T2((1.0, Z_AX + PLINTH_V + 0.8)), f=font(24))
    note(dr, (470, 960), f'post {POST_V1 - RAIL_TOP_V:.2f} mm tall, flush\nwith the roof', lead=T2((22.0, Z_AX + POST_V1 - 0.6)), f=font(24))
    note(dr, (800, 960), f'cross-bar behind the post:\n{POST_V1 - BAR_V0:.2f} mm deep, square faces', lead=T2((24.5, Z_AX + 19.8)), f=font(24))
    note(dr, (40, 1390), 'tab: 23 mm long, 2 mm thick, part of the roof.\nThe pull runs straight along it.', lead=T2((10.0, Z_AX + 19.8)), f=font(24))
    note(dr, (700, 1390), 'thumbnail scoop under the tip:\nlift 2.2 mm (6.5 N), slide the lid left', lead=T2((28.0, Z_AX + 17.6)), f=font(24))
    save(img, 'backpack4-lid-section.png')

    # 5. the battery end cover -------------------------------------------------------------------------------------------
    img = canvas()
    dr = header(img, 'Battery end cover: a bayonet', ['Top: cut along the battery through an ear, cover locked. Cover orange.',
                                                     'Bottom: the power-switch end, cover locked (left) and at the entry position (right).'])
    ang = -PHI_LOCK                                                                # turn everything so the ears lie in the plane v = 0
    axis_pt = (0, Y_AX, Z_AX)
    clipc = M.box3(X0 - 6, Y_AX - 20, Z_AX - 20, X0 + 16, Y_AX + 20, Z_AX + 20)
    half = M.box3(X0 - 6, Y_AX - 20, Z_AX - 20, X0 + 16, Y_AX + 1.5, Z_AX + 20)
    parts = [trimesh.boolean.intersection([C.turned(trimesh.boolean.intersection([m, clipc], engine='manifold'), ang, (1, 0, 0), axis_pt), half], engine='manifold') for m in (body, cover, s['battery'])]
    def sec_z(m, z):
        return [np.array(p) for p in M.to_manifold(m).slice(z).to_polygons()]
    scl3 = 27.0
    T3 = lambda p: (120 + (p[0] - (X0 - 3)) * scl3, 240 + (p[1] - (Y_AX - 17)) * scl3)
    scy = lambda m: [np.c_[r[:, 0], r[:, 1]] for r in sec_z(m, Z_AX + 0.01)]
    fill_rings(img, scy(parts[2]), C_BATT, T3); fill_rings(img, scy(parts[0]), C_POST, T3); fill_rings(img, scy(parts[1]), C_COVER, T3)
    dr = ImageDraw.Draw(img)
    note(dr, (640, 250), f'ear: {R_EAR - R_SEAT:.1f} mm behind a {LEDGE} mm ledge\nof solid collar (it stood on the bed)', lead=T3((X0 + LEDGE + 0.5, Y_AX - 13.3)), f=font(24))
    note(dr, (640, 420), 'battery pushes here: the load goes\nthrough the disc into both ears', lead=T3((X0 + LEDGE + COVER_T[COVER_NOM] + 0.15, Y_AX - 6)), f=font(24))
    note(dr, (640, 590), 'half shown: the other ear is\nopposite, below the centre line', f=font(24))
    frame2 = np.array([[x, y, z] for x in (X0 - 2, X0 + 12) for y in (Y_AX - 18, Y_AX + 30) for z in (-5, 36)])
    for k, (phi, x_off) in enumerate(((PHI_LOCK, 0.0), (PHI_CHAN, -9.0))):
        cv = C.place_cover(covers[COVER_NOM], COVER_NOM, phi, x_off)
        end = trimesh.boolean.intersection([body, M.box3(X0 - 1, -50, -50, X0 + 14, 200, 60)], engine='manifold')
        cam = Cam((0.80, 0.25, -0.55)).fit(pp(frame2), (0, 0, W, H))
        sub = picture(cam, P([(end, C_BODY, 0.18), (cv, C_COVER, 0.2)]))
        sub = sub.crop((150, 250, 1050, 1250)).resize((560, 622))
        img.paste(sub, (30 + 580 * k, 830))
    dr = ImageDraw.Draw(img)
    note(dr, (40, 780), 'locked: the two latch teeth sit in the entry channels', f=font(24))
    note(dr, (620, 780), 'entry: ears in line with the channels, 34 deg from locked', f=font(24))
    note(dr, (40, 1420), 'To fit: push in, turn clockwise until it clicks. To remove: pinch the two nubs together, turn anticlockwise, pull.', f=font(22))
    save(img, 'backpack4-cover-section.png')

    # 6. exploded -----------------------------------------------------------------------------------------------------------
    ex = [(body, C_BODY, 0.18), (im3.moved(lid, (0, 0, 32)), C_LID, 0.22), (C.place_cover(covers[COVER_NOM], COVER_NOM, PHI_CHAN, -20.0), C_COVER, 0.2),
          (im3.moved(s['battery'], (-48, 0, 0)), C_BATT, 0.15), (im3.moved(s['board'], (62, 0, 0)), C_PCB, 0.15),
          (im3.moved(s['board_plug'], (78, 0, 0)), C_PLUG, 0.15), (im3.moved(s['battery_plug'], (0, -16, 0)), C_PLUG, 0.15)]
    pts = np.vstack([pp(m.vertices) for m, _, _ in ex])
    cam = Cam((-0.35, 0.45, -0.82)).fit(pts, (60, 300, W - 60, H - 260))
    img = picture(cam, P(ex))
    dr = header(img, 'v4 exploded', ['Battery and its cover go in at the power-switch end. Board and wires slide in',
                                    'from the link end. The lid slides on from the power-switch end.'])
    note(dr, (50, 300), 'lid (shown lifted; it really slides\nalong the two rails)', f=font(26))
    note(dr, (50, 1270), 'battery, then cover A, B or C\n(2.2 / 2.8 / 3.4 mm: take the one\nthat leaves no end play)', f=font(26))
    note(dr, (700, 1270), 'ESP32 with its wires:\nslides in along the pin channels', f=font(26))
    save(img, 'backpack4-exploded.png')

    # 7. how to open ----------------------------------------------------------------------------------------------------------
    cam = Cam((0.20, 0.45, -0.87)).fit(pp(frame), (40, 280, W - 40, H - 330))
    op = [(body, C_BODY, 0.18), (im3.moved(lid, (-26, 0, 0)), C_LID, 0.22), (cover, C_COVER, 0.2)] + inner + [(s['cable'], C_CABLE, 0.2)]
    img = picture(cam, cons + P(op))
    dr = header(img, 'How to open and close', ['Shown with the lid slid 26 mm towards the power-switch end.', 'Nothing has to come off the console.'])
    a, b = cam.d((20, Y_AX - 7, zt + 2)), cam.d((-6, Y_AX - 7, zt + 2))
    dr.line([a, b], fill=(20, 20, 20), width=7)
    dr.polygon([b, (b[0] + 22, b[1] - 13), (b[0] + 22, b[1] + 13)], fill=(20, 20, 20))
    note(dr, (40, 300), '1  thumbnail in the scoop, under the\n   tip of the tab: lift it 2 to 3 mm', lead=cam.d((28 - 26, Y_AX - 7, zt)), f=font(26))
    note(dr, (640, 310), '2  slide the lid towards the\n   power-switch end and off', lead=cam.d((-30, Y_AX + 10, zt)), f=font(26))
    note(dr, (660, 1080), 'post the tab\'s window\nwas hooked over', lead=cam.d((22, Y_AX - 7, zt)), f=font(26))
    note(dr, (40, 1190), 'To close: lay the spare cable in its hairpin, start the lid on both rails at the\npower-switch end, push it home. The tab rides up the ramp and drops over the post\nwith a click; it then lies flush with the roof. If it stands proud, it is not locked.', f=font(24))
    note(dr, (40, 1350), 'Battery out: pinch the two nubs on the end cover, turn it anticlockwise 34 deg, pull. Push the battery\nout with a finger through the hole at the link end. The lid can stay on.', f=font(24))
    save(img, 'backpack4-open.png')


if __name__ == '__main__':
    main()
