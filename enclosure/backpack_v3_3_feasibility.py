"""Backpack v3.3 feasibility: ordinary USB-C to USB-C cable, battery -> ESP32's own USB port, board flipped end for end.
Run: .venv/bin/python enclosure/backpack_v3_3_feasibility.py

This is NOT a generator. It takes the v3 model as it is (printed body), flips the board, puts a straight plug in each
port and measures what collides and how much room is missing. It writes one picture, backpack33-feasibility.png.
Nothing of v3 / v3.1 / v3.2 is touched.
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backpack_v3 as v3
from backpack_v3 import (rb3, overlap, union, Y_AX, Z_AX, X0, XE, PK_X0, PK_X1, POCKET_L, BOARD_L, USB_OVERHANG, USB_YR, PLUG_L, PLUG_W, PLUG_T, PLUG_ENV,
                         PORT_X, BATTERY_D, YR_LID, YR_FACE, SOCK_X0, FIN_X0, YR_FIN, HALF_W, POCKET_W, R_OUT)
import backpack_v3_1 as N
import backpack_v3_2 as V

# ---- assumptions for the cable (not measured) ---------------------------------------------------------------------------
CABLE_LEN = 305.0          # end to end, both plugs included (owner: 12 in)
CABLE_D = 4.0              # ASSUMED 3.5..4 mm round
BEND_R = 10.0              # ASSUMED smallest centre-line bend radius (2.5 x diameter: tight but usual for a thin USB 2 cable; 15 would be kinder)
GAP = 0.5                  # air between two plugs / between a plug and a cable

if __name__ == '__main__':
    K = v3.under_solid()
    body = V.build_body(K)
    lid = V.build_lid(K)
    s = v3.standins()
    # board flipped end for end: same pocket, USB connector now at the +x (link-port) end, still on the centre line
    bx0 = PK_X0 + (POCKET_L - BOARD_L) / 2
    bx1 = bx0 + BOARD_L
    usb_face = bx1 + USB_OVERHANG
    bp = (usb_face, usb_face + PLUG_L, USB_YR - 0.2 - PLUG_T / 2, USB_YR - 0.2 + PLUG_T / 2, -PLUG_W / 2, PLUG_W / 2)     # board plug: x0, x1, yr0, yr1, zr0, zr1
    board_plug = rb3(*bp)
    print('board flipped, straight plug in its USB port (PLUG_L x PLUG_W x PLUG_T = %g x %g x %g):' % (PLUG_L, PLUG_W, PLUG_T))
    print(f'  board x {bx0:.2f}..{bx1:.2f} (it is already hard against the power-switch end: {bx0 - PK_X0:.2f} mm of play); connector face at x {usb_face:.2f}; '
          f'plug body x {bp[0]:.2f}..{bp[1]:.2f}, yr {bp[2]:.2f}..{bp[3]:.2f}, zr +-{PLUG_W / 2}')
    inner_end = XE - 1.6
    print(f'  the pack\'s inside ends at x {inner_end:.2f}, its outside at {XE:.2f}: the plug alone is {bp[1] - inner_end:.2f} mm too long for the inside and {bp[1] - XE:.2f} mm past the outside, '
          f'before its cable has turned at all')
    print(f'  it also needs yr up to {bp[3]:.2f}; the lid\'s inner face is at {YR_LID:.2f} ({bp[3] - YR_LID:.2f} mm into a {YR_FACE - YR_LID:.1f} mm wall): that one is easy, a recess in the lid')
    print('  overlap of the board plug with what is there now (mm3):')
    for k in ('plug_a', 'plug_b', 'battery_plug'):
        print(f'    battery plug, {dict(plug_a="port across the battery (8 along x)", plug_b="port along the battery (13 along x)", battery_plug="13 x 13 envelope")[k]}: {overlap(board_plug, s[k]):.0f}')
    print(f'    v3.2 lid: {overlap(board_plug, lid):.0f}   v3.2 body: {overlap(board_plug, body):.0f}   battery plug part B: {overlap(board_plug, N.build_plug("B")):.0f}')
    # the crossing
    e = PLUG_ENV / 2
    bat_x = (PORT_X - e, PORT_X + e)
    print('the crossing:')
    print(f'  battery plug: leaves the battery\'s side at x {bat_x[0]:.2f}..{bat_x[1]:.2f}, straight down the console from yr {BATTERY_D / 2:.2f} to {BATTERY_D / 2 + PLUG_L:.2f}, zr +-{PLUG_T / 2}..{e}')
    print(f'  board plug: a rigid bar along x through yr {bp[2]:.2f}..{bp[3]:.2f}, zr +-{PLUG_W / 2}, from x {bp[0]:.2f} to {bp[1]:.2f}. Both are centred on zr = 0 (the board\'s port and the battery\'s port are both on the bar\'s centre plane),')
    print(f'  so they share x {max(bat_x[0], bp[0]):.2f}..{min(bat_x[1], bp[1]):.2f} ({min(bat_x[1], bp[1]) - max(bat_x[0], bp[0]):.1f} mm) at the same height. These are two rigid plug bodies, not cables: they cannot cross.')
    need = (BOARD_L + USB_OVERHANG) + PLUG_L + (BEND_R + CABLE_D / 2) + GAP + PLUG_ENV
    have = inner_end - PK_X0
    print(f'  length needed along the pocket if they are simply put one after the other: board {BOARD_L + USB_OVERHANG:.1f} + plug {PLUG_L:.0f} + cable turn {BEND_R + CABLE_D / 2:.0f} + gap {GAP} + battery plug {PLUG_ENV:.0f} = {need:.1f} mm; '
          f'the pocket is {have:.1f} mm inside -> {need - have:.0f} mm short')
    # tilting the battery in its bore so that its plug passes over the board plug (or over just its cable)
    def tilt_to_clear(h, y_near, z_clear):
        for th in np.radians(np.arange(0, 90, 0.5)):
            if y_near * np.tan(th) - h / np.cos(th) >= z_clear:
                return th
    r_tip = BATTERY_D / 2 + PLUG_L
    zroof = Z_AX + v3.ZR_TOP
    print('  turning the battery in its bore so its plug leaves at an angle (it can only leave radially):')
    for nm, h in (('port along the battery (plug 8 thick)', PLUG_T / 2), ('either way round (13)', e)):
        th = tilt_to_clear(h, bp[2], PLUG_W / 2 + GAP)
        top = Z_AX + r_tip * np.sin(th) + h * np.cos(th)
        th2 = tilt_to_clear(h, bp[2] + PLUG_T / 2 - CABLE_D / 2, CABLE_D / 2 + GAP)
        top2 = Z_AX + r_tip * np.sin(th2) + h * np.cos(th2)
        print(f'    {nm}: over the board\'s PLUG needs {np.degrees(th):.0f} deg -> its tip ends {top - zroof:+.1f} mm above the roof (a hump at y {Y_AX + r_tip * np.cos(th) - 12:.0f}..{Y_AX + r_tip * np.cos(th):.0f}); '
              f'over just the board\'s CABLE (battery moved {PLUG_ENV:.0f} mm out so the two plugs are end to end) needs {np.degrees(th2):.0f} deg -> {top2 - zroof:+.1f} mm; tilting down instead is blocked by the console unless the plug hangs off its side edge')
    # slack
    free = CABLE_LEN - 2 * PLUG_L
    turn = 2 * np.pi * (zroof - 3.2 - CABLE_D) / 2
    print('the slack:')
    print(f'  {CABLE_LEN:.0f} - 2 x {PLUG_L:.0f} = {free:.0f} mm of {CABLE_D} mm cable = {free * np.pi * CABLE_D ** 2 / 4 / 1000:.1f} cm3 of copper and jacket; the shortest sensible route between the two plugs uses about 65 mm, leaving about {free - 65:.0f} mm to stow')
    print(f'  as a coil with {BEND_R} mm bend radius: {2 * np.pi * (BEND_R + 1):.0f} mm per turn -> {(free - 65) / (2 * np.pi * (BEND_R + 1)):.1f} turns, a drum {2 * (BEND_R + 1) + CABLE_D:.0f} mm across and {np.ceil((free - 65) / (2 * np.pi * (BEND_R + 1))) * CABLE_D:.0f} mm thick')
    bay = (SOCK_X0 - PK_X1) * (YR_LID - R_OUT) * POCKET_W / 1000
    print(f'  free room inside the present pod: the wiring bay, {SOCK_X0 - PK_X1:.1f} x {YR_LID - R_OUT:.1f} x {POCKET_W} mm = {bay:.1f} cm3, and the board\'s plug now runs through the middle of it. No drum fits anywhere inside.')
    print(f'  the only place for a drum that is not grip, velcro, AA door or cartridge is past the link-port end of the bar (round the same axis as the battery): +{np.ceil((free - 65) / (2 * np.pi * (BEND_R + 1))) * CABLE_D + 1.5:.0f} mm of pack length, over the link port and the volume wheel. '
          f'Left outside instead, {free - 65:.0f} mm is one loop {(free - 65) / np.pi:.0f} mm across or a two-turn coil {(free - 65) / np.pi / 2:.0f} mm across.')
    shortest = bat_x[0] - GAP - usb_face
    print(f'note: the slack is not what blocks this. Any straight plug longer than {shortest:.1f} mm in the board\'s port reaches the battery\'s plug; no USB-C plug is that short.')
    print('conclusion: with two straight plugs the flipped board cannot be made to work inside this pod, nor with small growth. Options: BACKPACK_V3.md, "v3.3".')

    # ---- picture: plan view (x across, y down the console), everything at the plugs' height ------------------------------
    Wd, Hd, sc = 1600, 1250, 13.0
    ox, oy = 800, 150
    T = lambda x, y: (ox + x * sc, oy + (y - 25) * sc)
    img = Image.new('RGB', (Wd, Hd), (246, 245, 242)); d = ImageDraw.Draw(img)
    from backpack_v3_images import font
    R = lambda x0, y0, x1, y1, **kw: d.rectangle([T(x0, y0), T(x1, y1)], **kw)
    d.text((40, 24), 'v3.3 check: straight USB-C plugs in both ports, board flipped', fill=(28, 30, 36), font=font(44, True))
    d.text((42, 84), 'Plan view at the height of both ports (looking at the back of the console, top edge up). Sizes from the model; plugs 30 x 13 x 8 as assumed.', fill=(96, 100, 110), font=font(24))
    R(-HALF_W, 25, HALF_W, 95, fill=(214, 210, 226))                                           # console
    R(X0, Y_AX - R_OUT, XE, Y_AX + YR_FACE, outline=(40, 44, 52), width=4, fill=(236, 236, 238))  # pod
    R(FIN_X0, Y_AX + YR_FACE, XE, Y_AX + YR_FIN, outline=(40, 44, 52), width=4, fill=(236, 236, 238))
    R(v3.BAT_X0, Y_AX - BATTERY_D / 2, v3.BAT_X1, Y_AX + BATTERY_D / 2, fill=(150, 200, 50), outline=(60, 90, 20))
    R(bx0, Y_AX + v3.YR_PIN + v3.PIN_LEN, bx1, Y_AX + v3.YR_PIN + v3.PIN_LEN + 1.6, fill=(30, 90, 160))
    R(bx0, Y_AX + v3.YR_PIN, bx1, Y_AX + v3.YR_PIN + v3.BOARD_H, outline=(30, 90, 160), width=3)
    R(bx1 - 6, Y_AX + USB_YR - 1.6, usb_face, Y_AX + USB_YR + 1.6, fill=(150, 152, 160))
    ov = Image.new('RGBA', img.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    od.rectangle([T(bp[0], Y_AX + bp[2]), T(bp[1], Y_AX + bp[3])], fill=(244, 114, 48, 190), outline=(150, 60, 10, 255), width=3)
    od.rectangle([T(bat_x[0], Y_AX + BATTERY_D / 2), T(bat_x[1], Y_AX + BATTERY_D / 2 + PLUG_L)], fill=(37, 125, 224, 170), outline=(15, 60, 130, 255), width=3)
    od.rectangle([T(max(bat_x[0], bp[0]), Y_AX + bp[2]), T(min(bat_x[1], bp[1]), Y_AX + bp[3])], fill=(220, 30, 30, 235), outline=(120, 0, 0, 255), width=4)
    cx, cy = bp[1], Y_AX + (bp[2] + bp[3]) / 2 + BEND_R
    od.arc([T(cx - BEND_R, cy - BEND_R), T(cx + BEND_R, cy + BEND_R)], 270, 360, fill=(244, 114, 48, 255), width=int(CABLE_D * sc))
    img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB'); d = ImageDraw.Draw(img)
    f = font(25)
    def lab(txt, at, to):
        w = max(d.textlength(t, font=f) for t in txt.split('\n')); hh = 32 * len(txt.split('\n'))
        d.line([(at[0] + w / 2, at[1] + hh / 2), to], fill=(28, 30, 36), width=3)
        d.rounded_rectangle([at[0] - 10, at[1] - 6, at[0] + w + 10, at[1] + hh + 4], 8, fill=(255, 255, 255), outline=(200, 200, 205), width=2)
        for k, t in enumerate(txt.split('\n')):
            d.text((at[0], at[1] + 32 * k), t, fill=(28, 30, 36), font=f)
    lab('battery (in its bore)', (120, 200), T(-20, Y_AX))
    lab('ESP32 on edge, flipped:\nUSB port now at the link-port end', (60, 640), T(-15, Y_AX + 19.5))
    lab('board\'s plug: rigid for 30 mm,\nends 0.4 mm PAST the end of the pack', (840, 700), T(22, Y_AX + bp[3]))
    lab('battery\'s plug, in the bay\nunder the fin (as now)', (1180, 900), T(PORT_X + 4, Y_AX + 36))
    lab('the two plug bodies share this\n12.5 x 8 mm at the same height', (1180, 250), T(35, Y_AX + 21))
    lab('and this is the smallest turn\nthe board\'s cable can then make\n(10 mm radius): outside the pack', (1180, 500), T(cx + 7.5, cy - 7.5))
    lab('console (78 wide)', (120, 930), T(-30, 88))
    d.text((42, Hd - 150), f'Along the pocket: board {BOARD_L + USB_OVERHANG:.0f} + plug {PLUG_L:.0f} + turn {BEND_R + CABLE_D / 2:.0f} + battery plug {PLUG_ENV:.0f} = {need:.0f} mm needed, {have:.0f} mm there: {need - have:.0f} mm short.', fill=(28, 30, 36), font=font(28, True))
    d.text((42, Hd - 105), f'And {free - 65:.0f} mm of slack cable (a drum about 26 mm across, 12 mm thick) has no room inside the pod at all.', fill=(28, 30, 36), font=font(28, True))
    d.text((42, Hd - 60), 'Not built. The ways out, and what each costs, are in BACKPACK_V3.md under "v3.3".', fill=(170, 40, 40), font=font(28, True))
    img.save(os.path.join(HERE, 'backpack33-feasibility.png'))
    print('wrote enclosure/backpack33-feasibility.png')
