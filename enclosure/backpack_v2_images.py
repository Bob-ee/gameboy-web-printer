"""Pictures for backpack_v2.py (called from its __main__; not run on its own).
Writes enclosure/backpack2-views.png, backpack2-loaded.png, backpack2-gapmap.png, backpack2-profile.png.
The design frame (x right, y DOWN, z towards the viewer when looking at the back) is left-handed, so meshes are
mirrored in y before they are drawn; all pictures then show the real, un-mirrored object."""
import os
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from backpack import shade

HERE = os.path.dirname(os.path.abspath(__file__))
def font(sz):
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()
F11, F13, F16 = font(12), font(14), font(18)
GREY, LID, CONS, FRONT = (150, 150, 158), (205, 180, 135), (120, 170, 150), (95, 140, 125)
BATT, BOARD, PLUG, SPLICE, CABLE, LINK = (70, 170, 80), (60, 100, 210), (210, 60, 50), (150, 80, 190), (240, 150, 30), (220, 60, 170)
ZCOL = [(255, 225, 90), (130, 200, 255), (255, 170, 170), (255, 170, 170)]

def phys(m):
    p = trimesh.Trimesh(m.vertices * [1, -1, 1], m.faces[:, ::-1], process=False)
    return p

def surface(M, mask=None, lift=0.0, step=2, top=None):
    """Render-only drape of the scanned back (design frame), optionally limited to a mask."""
    h = M.HMAP - M.H_FLAT - M.VELCRO + lift
    if top is not None:                                   # drape over the pack where it covers the console
        h = np.where(np.isfinite(top), top + lift, h)
    ok = np.isfinite(h) if mask is None else (np.isfinite(h) & mask)
    h, ok = h[::step, ::step], ok[::step, ::step]
    xs, ys = M.XS[::step], M.YS[::step]
    gx, gy = np.meshgrid(xs, ys)
    v = np.c_[gx.ravel(), gy.ravel(), np.nan_to_num(h).ravel()]
    idx = np.arange(h.size).reshape(h.shape)
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]
    good = (ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, 1:] & ok[1:, :-1]).ravel()
    f = np.vstack([np.c_[a.ravel(), b.ravel(), c.ravel()][good], np.c_[a.ravel(), c.ravel(), d.ravel()][good]])
    return trimesh.Trimesh(v, f, process=False)

def shifted(m, dx):
    m.apply_translation((dx, 0, 0))
    return m

def label(img, lines, xy=(10, 8), f=None):
    d = ImageDraw.Draw(img)
    for k, t in enumerate(lines):
        d.text((xy[0], xy[1] + k * 19), t, fill=(0, 0, 0), font=f or F13)
    return img

def grid_sheet(tiles, cols, path):
    w, h = max(t.width for t in tiles), max(t.height for t in tiles)
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new('RGB', (w * cols, h * rows), 'white')
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * w, (k // cols) * h))
    sheet.save(path)
    print('wrote', os.path.relpath(path, os.path.dirname(HERE)))

def render(M, body, lid, feel, s, d):
    zl = -M.H_FLAT - M.VELCRO
    front = trimesh.creation.box(bounds=[[-M.HALF_W, 0, zl - M.FRONT_T], [M.HALF_W, 133.5, zl + 1.0]])
    cons = [(phys(surface(M)), CONS), (phys(front), FRONT)]
    zones = []
    for k, (x0, x1, y0, y1, name, lim) in enumerate(d['zones'][:2]):
        mask = (M.XS[None, :] > x0) & (M.XS[None, :] < x1) & (M.YS[:, None] > y0) & (M.YS[:, None] < y1)
        zones.append((phys(surface(M, mask, 0.35, 1, d['T'] if k == 0 else None)), ZCOL[k]))
    for k, (x0, x1, y0, y1, name, lim) in enumerate(d['zones'][2:]):      # side zones: slabs beside the console
        zones.append((phys(trimesh.creation.box(bounds=[[x0 if x0 > 0 else -44, y0, zl - 4], [44 if x0 > 0 else x1, y1, zl + 10]])), ZCOL[2 + k]))
    px = M.PK_X0 + (M.POCKET_L - M.BOARD_L) / 2 + 50.1 + M.PLUG_L
    yz = lambda u, w: (M.Y0S + u * M._c - w * M._s, u * M._s + w * M._c)
    y0, z0 = yz(M.UC, M.USB_W)
    r = M.R_GROOVE + 2.0
    esp_cable = M.tube(np.array([[px, y0, z0], [px + 8, y0 - 1, z0 + 1], [px + 15, y0 - 7, z0 + 4], [px + 16, y0 - 16, z0 + 6], [px + 10, y0 - 24, z0 + 4],
                                 [36, M.Y_AX + r + 2, M.Z_AX - 4], [28, M.Y_AX + r, M.Z_AX - 1], [M.SPOOL_X0 + 10, M.Y_AX + r, M.Z_AX]]))
    bp = s['battery_plug_side']
    ca, sa = np.cos(np.radians(M.BPLUG_ANGLE)), np.sin(np.radians(M.BPLUG_ANGLE))
    tip = np.array([M.PORT_X, M.Y_AX + 54 * ca, M.Z_AX + 54 * sa])
    bat_cable = M.tube(np.array([tip, tip + [-4, 9 * ca, 9 * sa - 2], tip + [-14, 12 * ca, 9 * sa - 8], tip + [-18, 4, -14],
                                 [M.SPOOL_X0 + 3, M.Y_AX + r * 0.8, M.Z_AX + r * 0.7], [M.SPOOL_X0 + 2, M.Y_AX, M.Z_AX + r]]))
    ly, lz = yz(3.5, M.FLOOR + 2.5)
    link = M.tube(np.array([[M.HOOD_X1 - 4, ly + 6, lz + 14], [34.5, ly, lz], [44, ly - 2, lz - 2], [56, ly - 10, lz - 8], [64, 44, zl - 2], [M.HALF_W + 32, 33, zl + 1]]))
    guts = [(phys(s['battery']), BATT), (phys(s['board']), BOARD), (phys(s['esp_plug']), PLUG), (phys(bp), PLUG), (phys(s['splice']), SPLICE),
            (phys(s['cable_spool']), CABLE), (phys(esp_cable), CABLE), (phys(bat_cable), CABLE), (phys(link), LINK), (phys(s['link_plug']), LINK)]
    pack = [(phys(body), GREY), (phys(lid), LID)]

    # 1. the pack on the scanned console, with hand zones
    S = (760, 600)
    tiles = [label(shade(cons + zones + pack + guts[:1], (1, 0, 0), S), ['SIDE, seen from the power-switch (-x) side. Top of the console is on the right.']),
             label(shade(cons + zones + pack + guts[:1], (0, 1, 0), S), ['END, seen from the bottom edge looking up the back. +x (link port) is on the left.']),
             label(shade(cons + zones + pack + guts[:1], (0, 0, -1), S, up=(0, 1, 0)), ['BACK. Top edge up, +x (link port side) on the right.']),
             label(shade(cons + zones + pack + guts[:1], (0.55, 0.55, -0.6), S), ['3/4 from the power-switch side and below (the clean side).']),
             label(shade(cons + zones + pack + guts, (-0.6, 0.5, -0.6), S), ['3/4 from the link-port side: the cable side, loaded.']),
             label(Image.new('RGB', S, 'white'), [
                 'Grey = body, tan = sliding lid with the hood, green = battery.',
                 'Teal = console back from the laser scan (battery door estimated).',
                 '',
                 'Hand zones painted on the console:',
                 '  yellow  index fingers: on the low shelf (painted on the lid),',
                 '          hooked against the bar',
                 '          (x -32..0 is flat lid; the hood ramp starts at x = 0.5)',
                 '  blue    middle / ring / little fingers: nothing below y 100.5',
                 '  pink    the two sides: nothing on the power-switch side;',
                 '          nothing on the link side below y 92',
                 '',
                 f'Bar top {M.Z_AX + M.R_OUT + M.H_FLAT + M.VELCRO + M.FRONT_T:.1f} mm overall, wound cable {M.Z_AX + M.R_CABLE + M.H_FLAT + M.VELCRO + M.FRONT_T:.1f}, shelf 42-46,',
                 'hood 55-57 (v1: 57.1 over the whole back).',
                 'Cable side (+x): battery plug (red, rises 24 deg), ESP32 plug (red),',
                 'USB cable (orange, route is illustrative), link cable (magenta).'], (20, 20))]
    grid_sheet(tiles, 3, os.path.join(HERE, 'backpack2-views.png'))

    # 2. loaded
    tiles = [label(shade(cons + pack[:1] + guts, (-0.45, 0.5, -0.75), S), ['Loaded, lid removed. Link-port side nearest.']),
             label(shade(cons + pack[:1] + guts, (0, 0, -1), S, up=(0, 1, 0)), ['Loaded, lid removed, plan view of the back (+x right).']),
             label(shade(cons + pack + guts, (-1, 0, 0), S), ['Loaded with lid, seen from the link-port (+x) side. Top of the console on the left.']),
             label(shade(pack[:1] + guts[:5], (0.2, -0.75, -0.6), S), ['Body + parts from above the top edge (no console).']),
             label(shade([(M.to_bed(body), GREY), (shifted(M.to_bed(lid), 45), LID)], (0.5, 0.6, -0.6), S),
                   ['As printed: both parts stand on their -x end (shown un-mirrored).']),
             label(shade([(phys(feel), (190, 190, 120))] + cons, (0.55, 0.55, -0.6), S), ['Feel-test print (one piece, with a 3 mm block where the velcro goes).'])]
    grid_sheet(tiles, 3, os.path.join(HERE, 'backpack2-loaded.png'))

    # 3. gap map
    sc, ox, oy = 7, 70, 70
    W, H = ox + 80 * sc + 520, oy + 134 * sc + 40
    img = Image.new('RGB', (W, H), 'white')
    gap, foot, good = d['gap'], d['foot'], d['good']
    stops = np.array([0.0, 1.0, 2.0, 3.0, 5.0, 9.0]); cols = np.array([(150, 0, 30), (235, 80, 50), (250, 190, 90), (120, 200, 120), (120, 190, 210), (30, 60, 130)], float)
    rgb = np.stack([np.interp(np.nan_to_num(gap, nan=9), stops, cols[:, k]) for k in range(3)], -1)
    base = np.where(np.isfinite(M.HMAP)[..., None], np.array([222, 222, 222.0]), 255.0)
    pic = np.where(foot[..., None] & np.isfinite(gap)[..., None], rgb, base)
    pic[foot & ~np.isfinite(gap)] = (255, 255, 255)
    img.paste(Image.fromarray(pic.astype(np.uint8)).resize((80 * sc, 134 * sc), Image.NEAREST), (ox, oy))
    dr = ImageDraw.Draw(img)
    P = lambda x, y: (ox + (x + 40) * sc, oy + y * sc)
    def rect(x0, x1, y0, y1, col, w=2):
        dr.rectangle([P(x0, y0), P(x1, y1)], outline=col, width=w)
    edge = np.zeros_like(foot); edge[:, 1:] |= foot[:, 1:] != foot[:, :-1]; edge[1:, :] |= foot[1:, :] != foot[:-1, :]
    for j, i in zip(*np.where(edge)):
        dr.rectangle([ox + i * sc / 2 - 1, oy + j * sc / 2 - 1, ox + i * sc / 2 + 1, oy + j * sc / 2 + 1], fill=(0, 0, 0))
    ge = np.zeros_like(good); ge[:, 1:] |= good[:, 1:] != good[:, :-1]; ge[1:, :] |= good[1:, :] != good[:-1, :]
    for j, i in zip(*np.where(ge)):
        dr.point((ox + i * sc / 2, oy + j * sc / 2), fill=(0, 90, 0))
    rect(-30, 30, 73, 113, (90, 90, 90), 1); dr.text(P(-29, 105), 'AA battery door (estimated surface)', fill=(60, 60, 60), font=F11)
    rect(*M.FLAT, (0, 0, 0), 1)
    for k, (x0, x1, y0, y1, name, lim) in enumerate(d['zones']):
        rect(max(x0, -44), min(x1, 44), y0, y1, tuple(int(c * 0.75) for c in ZCOL[k]), 3)
    for nm, sx, ya, yb in (('link port', 1, 28, 38.5), ('volume', 1, 43.5, 52), ('power switch', -1, 29.5, 43)):
        dr.line([P(sx * 39.6, ya), P(sx * 39.6, yb)], fill=(200, 0, 160), width=5)
        dr.text((P(sx * 39.6, ya)[0] + (8 if sx > 0 else -6), P(0, ya)[1] - (0 if sx > 0 else 16)), nm, fill=(200, 0, 160), font=F11)
    cx, cy = P(d['com'][0], d['com'][1])
    dr.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=(0, 0, 0), width=3); dr.line([cx - 11, cy, cx + 11, cy], fill=(0, 0, 0)); dr.line([cx, cy - 11, cx, cy + 11], fill=(0, 0, 0))
    for X in range(-40, 41, 10):
        dr.text((P(X, 0)[0] - 8, oy - 18), str(X), fill=(0, 0, 0), font=F11)
    for Y in range(0, 131, 10):
        dr.text((ox - 30, P(0, Y)[1] - 6), str(Y), fill=(0, 0, 0), font=F11)
    dr.text((10, 10), 'Backpack v2 on the scanned back: gap from the underside to the console, on 3 mm velcro. Looking at the back, top up, +x = link-port side.', fill=(0, 0, 0), font=F16)
    tx, ty = ox + 80 * sc + 60, oy
    for k, (v, c) in enumerate(zip(stops, cols)):
        dr.rectangle([tx, ty + k * 24, tx + 22, ty + k * 24 + 18], fill=tuple(int(x) for x in c), outline=(0, 0, 0))
        dr.text((tx + 30, ty + k * 24 + 2), f'{v:g} mm' + (' (velcro: 3)' if v == 3 else '') + (' or more' if v == 9 else ''), fill=(0, 0, 0), font=F13)
    shelf = foot & (M.YS[:, None] > M.Y0S + 1)
    notes = ['Thick black outline: pack footprint.', 'Thin black box: flat zone of the console.',
             f'Green outline: velcro face within 0.5 mm of', f'  the 3 mm gap = {good.sum() * 0.25:.0f} mm2.',
             f'Cross in a circle: centre of mass of the', f'  loaded pack (x {d["com"][0]:+.1f}, y {d["com"][1]:.1f}).',
             f'Under the shelf: gap {np.nanmin(gap[shelf]):.1f} to {np.nanmax(gap[shelf & (np.abs(M.XS)[None, :] < 30)]):.1f} mm', '  (tilted 7 deg to follow the hump).',
             'Dark blue patch under the bar at x 13.6..29:', '  channel where the wound USB cable passes.',
             'Yellow / blue / pink boxes: hand zones', '  (index shelf / lower fingers / sides).',
             'Grey: console not covered by the pack.']
    for k, t in enumerate(notes):
        dr.text((tx, ty + 170 + k * 20), t, fill=(0, 0, 0), font=F13)
    img.save(os.path.join(HERE, 'backpack2-gapmap.png'))
    print('wrote enclosure/backpack2-gapmap.png')

    # 4. thickness profile
    W, H, ml, mt, pw, ph = 1500, 1060, 70, 50, 1380, 280
    img = Image.new('RGB', (W, H), 'white'); dr = ImageDraw.Draw(img)
    dr.text((ml, 12), 'Thickness of console + pack along the back (mm). Black dashed = first design (57.1 from y 27.5 to 127.6). Grey = bare console.', fill=(0, 0, 0), font=F16)
    for n, x in enumerate((0, -25, 25)):
        top = mt + n * (ph + 55)
        Q = lambda y, t: (ml + y / 134 * pw, top + ph - t / 70 * ph)
        for k, (x0, x1, y0, y1, name, lim) in enumerate(d['zones'][:2]):
            if x0 <= x <= x1:
                dr.rectangle([Q(y0, 70), Q(y1, 0)], fill=tuple(int(255 - (255 - c) * 0.45) for c in ZCOL[k]))
                dr.text((Q(y0, 0)[0] + 4, top + ph - 18), name.split(' (')[0], fill=(90, 90, 90), font=F11)
        dr.rectangle([Q(0, 70), Q(134, 0)], outline=(0, 0, 0))
        for t in range(0, 71, 10):
            dr.line([Q(0, t), Q(134, t)], fill=(225, 225, 225)); dr.text((ml - 26, Q(0, t)[1] - 7), str(t), fill=(0, 0, 0), font=F11)
        for y in range(0, 131, 10):
            dr.text((Q(y, 0)[0] - 8, top + ph + 4), str(y), fill=(0, 0, 0), font=F11)
        t, tc = d['prof'][x]
        def line(vals, col, w):
            pts = [Q(M.YS[j], vals[j]) for j in range(len(vals)) if np.isfinite(vals[j])]
            dr.line(pts, fill=col, width=w)
        line(d['cons'][x], (140, 140, 140), 3)
        line(tc, (240, 150, 30), 3)
        line(t, (30, 90, 200), 3)
        for a in np.arange(27.5, 127.6, 3):
            dr.line([Q(a, 57.1), Q(min(a + 1.6, 127.6), 57.1)], fill=(0, 0, 0), width=2)
        dr.text((ml + 8, top + 6), f'x = {x:+d} mm' + ('  (centre)' if x == 0 else '  (power-switch side)' if x < 0 else '  (link-port / cable side)') +
                f'   blue = pack, orange = pack with wound cable and plugs.   max {np.nanmax(t):.1f} (with cable {np.nanmax(tc):.1f}); '
                f'at y 70: {t[140]:.1f}, y 90: {t[180]:.1f}, y 110: {t[220]:.1f}', fill=(0, 0, 0), font=F13)
    dr.text((ml, H - 26), 'y = mm down from the top edge of the console', fill=(0, 0, 0), font=F13)
    img.save(os.path.join(HERE, 'backpack2-profile.png'))
    print('wrote enclosure/backpack2-profile.png')
