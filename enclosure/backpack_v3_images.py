"""Pictures for backpack_v3.py (called from its __main__; not run on its own). Writes enclosure/backpack3-*.png,
each one subject, portrait, sized to read on a phone.

The design frame (x right, y DOWN, z towards the viewer when looking at the back) is left-handed, so every mesh is
turned into the real object P = (x, -y, z) before it is drawn with an ordinary right-handed camera: no picture
here is a mirror image (the debossed PARTY PRINT reads the right way round in them for that reason)."""
import os
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, SS = 1200, 1500, 2                                  # picture size and supersampling

def font(sz, bold=False):
    for path, idx in (('/System/Library/Fonts/Avenir Next.ttc', 0 if bold else 5), ('/System/Library/Fonts/HelveticaNeue.ttc', 1 if bold else 0),
                      ('/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf', 0)):
        try:
            return ImageFont.truetype(path, sz, index=idx)
        except Exception:
            pass
    return ImageFont.load_default(size=sz)

INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_BODY, C_LID, C_CONS, C_FRONT = (62, 66, 76), (196, 48, 52), (176, 170, 196), (150, 144, 172)
C_BATT, C_CAP, C_PCB, C_METAL, C_PIN, C_PLUG = (150, 200, 50), (40, 44, 48), (30, 90, 160), (190, 192, 198), (212, 175, 55), (235, 235, 238)
C_SPLICE, C_LINK, C_RED, C_BLK, C_CC = (120, 90, 170), (120, 120, 128), (220, 50, 50), (30, 30, 30), (240, 240, 240)
S1, S2, S3 = (37, 125, 224), (244, 114, 48), (0, 184, 148)          # v1, v2, v3 (validated categorical slots 1-3)

def phys(m):
    return trimesh.Trimesh(m.vertices * [1, -1, 1], m.faces[:, ::-1], process=False)

def pp(p):
    p = np.atleast_2d(np.asarray(p, float))
    return p * [1, -1, 1]

def fine(m, edge=5.0):
    """Split long triangles so the simple rasteriser never has to fill a huge bounding box."""
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, edge, max_iter=12)
    return trimesh.Trimesh(v, f, process=False)

class Cam:
    """Orthographic camera on P coordinates. forward = viewing direction."""
    def __init__(self, forward, up=(0, 0, 1)):
        f = np.array(forward, float); self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, up); self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
    def fit(self, pts, box, margin=0):
        """Scale and place so that pts fill box = (x0, y0, x1, y1) in final pixels."""
        a, b = pts @ self.r, pts @ self.u
        self.sc = min((box[2] - box[0] - 2 * margin) / (a.max() - a.min()), (box[3] - box[1] - 2 * margin) / (b.max() - b.min()))
        self.ox = (box[0] + box[2]) / 2 - self.sc * (a.max() + a.min()) / 2
        self.oy = (box[1] + box[3]) / 2 + self.sc * (b.max() + b.min()) / 2
        return self
    def xy(self, p):
        p = np.atleast_2d(np.asarray(p, float))
        return np.c_[self.ox + self.sc * (p @ self.r), self.oy - self.sc * (p @ self.u)]
    def d(self, p):                                      # design-frame point -> pixel
        return tuple(self.xy(pp(p))[0])

def raster(cam, items):
    """z-buffer render of [(mesh in P, colour, shininess)] at SS x; returns RGB float image, depth and object id."""
    w, h = W * SS, H * SS
    zb = np.full((h, w), np.inf); col = np.zeros((h, w, 3)); oid = np.zeros((h, w), np.int32)
    key = np.array([-0.45, -0.35, 0.82]); key /= np.linalg.norm(key)
    fill = np.array([0.6, 0.5, 0.45]); fill /= np.linalg.norm(fill)
    hv = key - cam.f; hv /= np.linalg.norm(hv)
    for k, (m, c, shiny) in enumerate(items):
        n = m.face_normals
        facing = n @ (-cam.f)
        lam = 0.34 + 0.50 * np.clip(n @ key, 0, 1) + 0.16 * np.clip(n @ fill, 0, 1) + 0.10 * np.clip(facing, 0, 1)
        spec = shiny * np.clip(n @ hv, 0, 1) ** 24
        shade = np.clip(lam[:, None] * np.array(c)[None, :] + 255 * spec[:, None], 0, 255)
        t = m.triangles
        X = (cam.ox + cam.sc * (t @ cam.r)) * SS; Y = (cam.oy - cam.sc * (t @ cam.u)) * SS; Z = t @ cam.f
        for i in np.where(facing > -0.05)[0]:
            x, y, z = X[i], Y[i], Z[i]
            x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, w - 1)
            y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, h - 1)
            d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(d) < 1e-9 or x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
            b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
            c2 = 1 - a - b
            zz = a * z[0] + b * z[1] + c2 * z[2]
            ok = (a >= -1e-4) & (b >= -1e-4) & (c2 >= -1e-4) & (zz < zb[y0:y1 + 1, x0:x1 + 1])
            zb[y0:y1 + 1, x0:x1 + 1][ok] = zz[ok]
            col[y0:y1 + 1, x0:x1 + 1][ok] = shade[i]
            oid[y0:y1 + 1, x0:x1 + 1][ok] = k + 1
    return col, zb, oid

def boxblur(a, r):
    """Mean over a (2r+1) square, edges repeated (numpy only; PIL cannot blur float images)."""
    p = np.pad(a, r, mode='edge')
    c = np.cumsum(np.cumsum(np.pad(p, ((1, 0), (1, 0))), 0), 1)
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)

def picture(cam, items, bg=PAPER):
    """Shaded picture with soft contact shading and thin outlines between objects."""
    items = [(fine(m), c, s) for m, c, s in items]
    col, zb, oid = raster(cam, items)
    hit = np.isfinite(zb)
    zf = np.where(hit, zb, zb[hit].max() if hit.any() else 0)
    blur = boxblur(boxblur(zf, 8 * SS), 8 * SS)
    ao = 1 - np.clip((zf - blur) * 0.035, 0, 0.30)                       # darker where the surface is deeper than its surroundings
    col = col * ao[..., None]
    edge = np.zeros_like(hit)
    edge[:, 1:] |= oid[:, 1:] != oid[:, :-1]; edge[1:, :] |= oid[1:, :] != oid[:-1, :]
    jump = np.zeros_like(hit)
    jump[:, 1:] |= np.abs(zf[:, 1:] - zf[:, :-1]) > 2.5; jump[1:, :] |= np.abs(zf[1:, :] - zf[:-1, :]) > 2.5
    line = np.asarray(Image.fromarray(((edge | (jump & hit)) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8))) / 255.0
    col = col * (1 - 0.55 * line[..., None])
    out = np.where(hit[..., None], col, np.array(bg, float)[None, None, :])
    out = out * (1 - 0.5 * (line * ~hit)[..., None])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)

def canvas():
    return Image.new('RGB', (W, H), PAPER)

def header(img, title, sub=None):
    d = ImageDraw.Draw(img)
    d.text((48, 40), title, fill=INK, font=font(50, True))
    if sub:
        for k, line in enumerate(sub if isinstance(sub, (list, tuple)) else [sub]):
            d.text((50, 108 + k * 38), line, fill=INK2, font=font(29))
    return d

def note(d, xy, text, anchor=None, f=None, fill=INK, lead=None, box=True):
    """Label with an optional leader line to `lead` (pixel)."""
    f = f or font(28)
    lines = text.split('\n')
    wd = max(d.textlength(t, font=f) for t in lines); ht = len(lines) * (f.size + 7)
    x, y = xy
    if anchor == 'r':
        x -= wd
    if anchor == 'c':
        x -= wd / 2
    if lead is not None:
        cx = min(max(lead[0], x), x + wd); cy = y + ht / 2 if not (x <= lead[0] <= x + wd) else (y if lead[1] < y else y + ht)
        d.line([(cx, cy), lead], fill=INK, width=3)
        d.ellipse([lead[0] - 6, lead[1] - 6, lead[0] + 6, lead[1] + 6], fill=INK, outline=PAPER, width=2)
    if box:
        d.rounded_rectangle([x - 12, y - 8, x + wd + 12, y + ht + 4], 10, fill=(255, 255, 255), outline=(205, 205, 210), width=2)
    for k, t in enumerate(lines):
        d.text((x, y + k * (f.size + 7)), t, fill=fill, font=f)

def save(img, name):
    path = os.path.join(HERE, name)
    img.save(path, optimize=True)
    print('wrote', os.path.relpath(path, os.path.dirname(HERE)))

# ---- scene pieces -------------------------------------------------------------------------------------------
def tube(points, r, n=12):
    """Smooth cable through `points` (design frame): Catmull-Rom, then short cylinders and ball joints."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, 9)[:-1]:
            a, b, c, e = q[i - 1], q[i], q[i + 1], q[i + 2]
            out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (-a + 3 * b - 3 * c + e) * t ** 3))
    out.append(p[-1]); out = np.array(out)
    parts = [trimesh.creation.cylinder(radius=r, segment=[a, b], sections=n) for a, b in zip(out[:-1], out[1:]) if np.linalg.norm(b - a) > 1e-6]
    for a in out[1:-1]:
        s = trimesh.creation.icosphere(subdivisions=1, radius=r); s.apply_translation(a); parts.append(s)
    return trimesh.util.concatenate(parts)

def moved(m, d):
    m = m.copy(); m.apply_translation(d); return m

def console_meshes(M):
    zl = -M.H_FLAT - M.VELCRO
    back = M.heightfield_solid(M.XS[::2], M.YS[::2], (np.where(np.isfinite(M.HMAP), M.HMAP, -8.0) - M.H_FLAT - M.VELCRO)[::2, ::2], zl)
    from shapely.geometry import box
    front = trimesh.creation.extrude_polygon(box(-M.HALF_W, 0, M.HALF_W, 133.5).buffer(-9).buffer(9, 12), M.FRONT_T)
    front.apply_translation((0, 0, zl - M.FRONT_T))
    return [(phys(back), C_CONS, 0.10), (phys(front), C_FRONT, 0.10)]

def board_meshes(M, d=(0, 0, 0)):
    bx0 = M.PK_X0 + (M.POCKET_L - M.BOARD_L) / 2; bx1 = bx0 + M.BOARD_L
    p0 = M.YR_PIN + M.PIN_LEN
    r = lambda *a: moved(M.rb3(*a), d)
    out = [(r(bx0, bx1, p0, p0 + 1.6, -M.BOARD_W / 2, M.BOARD_W / 2), C_PCB, 0.15),
           (r(bx1 - 25.5, bx1 - 6.5, p0 + 1.6, p0 + 4.7, -8, 8), C_METAL, 0.5),                    # module can
           (r(bx1 - 6.4, bx1, p0 + 1.6, p0 + 2.4, -9, 9), (25, 25, 28), 0.1),                       # antenna
           (r(bx0 - M.USB_OVERHANG, bx0 + 6, M.USB_YR - 1.6, M.USB_YR + 1.6, -4.5, 4.5), C_METAL, 0.5),
           (r(bx0 + M.BTN_FROM_USB_END - 1.7, bx0 + M.BTN_FROM_USB_END + 1.7, p0 + 1.6, p0 + 3.4, M.BTN_OFF - 2, M.BTN_OFF + 2), (20, 20, 22), 0.2),
           (r(bx0 + M.BTN_FROM_USB_END - 1.7, bx0 + M.BTN_FROM_USB_END + 1.7, p0 + 1.6, p0 + 3.4, -M.BTN_OFF - 2, -M.BTN_OFF + 2), (20, 20, 22), 0.2),
           (r(bx0 + M.LED_FROM_USB_END - 1, bx0 + M.LED_FROM_USB_END + 1, p0 + 1.6, p0 + 2.4, 5.5, 7), (70, 150, 255), 0.6)]
    for s in (-1, 1):
        z0, z1 = sorted((s * M.PIN_ROW_IN, s * M.PIN_ROW_OUT))
        out.append((r(bx0 + 1, bx1 - 1, p0 - 2.5, p0, z0, z1), (22, 22, 24), 0.1))
        out.append((r(bx0 + 1.6, bx1 - 1.6, M.YR_PIN, p0 - 2.5, z0 + 0.9, z1 - 0.9), C_PIN, 0.5))
    return out

def battery_meshes(M, d=(0, 0, 0)):
    b = moved(M.tube(M.BAT_X0, M.BAT_X1 - 9, M.BATTERY_D / 2), d)
    c = moved(M.tube(M.BAT_X1 - 9, M.BAT_X1, M.BATTERY_D / 2), d)
    port = moved(M.rb3(M.PORT_X - 1.6, M.PORT_X + 1.6, M.BATTERY_D / 2 - 1, M.BATTERY_D / 2 + 0.15, -4.5, 4.5), d)
    return [(b, C_BATT, 0.25), (c, C_CAP, 0.2), (port, C_METAL, 0.5)]

def plug_meshes(M, d=(0, 0, 0)):
    r0 = M.BATTERY_D / 2
    body = moved(M.rb3(M.PORT_X - 4, M.PORT_X + 4, r0 + 0.3, r0 + 21, -6.5, 6.5), d)
    relief = moved(M.rb3(M.PORT_X - 2.8, M.PORT_X + 2.8, r0 + 21, r0 + 30, -3.4, 3.4), d)
    tip = moved(M.rb3(M.PORT_X - 1.3, M.PORT_X + 1.3, r0 - 6.2, r0 + 0.3, -4.2, 4.2), d)
    return [(body, C_PLUG, 0.3), (relief, (215, 215, 220), 0.2), (tip, C_METAL, 0.5)]

def link_meshes(M, s):
    zl = -M.H_FLAT - M.VELCRO
    lp = s['link_plug']
    c = lp.bounds
    y, z = Y_ = (c[0][1] + c[1][1]) / 2, zl + 1.0
    pts = [[c[1][0] - 1, y, z], [c[1][0] + 9, y + 2, z + 1], [c[1][0] + 15, y + 12, z + 4], [c[1][0] + 10, y + 22, z + 8],
           [M.XE + 12, M.Y_AX + M.LINK_YR + 1, M.LINK_Z + 1.5], [M.XE + 4, M.Y_AX + M.LINK_YR, M.LINK_Z], [M.XE - 9, M.Y_AX + M.LINK_YR, M.LINK_Z]]
    return [(lp, (92, 92, 100), 0.2), (tube(pts, M.LINK_D / 2), C_LINK, 0.2)]

def wires(M, d=(0, 0, 0)):
    """Pigtail (red 5 V, black GND, white CC) from the back of the plug, forward beside it and into the wiring bay."""
    r0 = M.BATTERY_D / 2
    out = []
    for k, c in enumerate((C_RED, C_BLK, C_CC)):
        z = M.Z_AX + (k - 1) * 1.8
        x0 = M.PORT_X + (k - 1) * 1.2
        pts = np.array([[x0, M.Y_AX + r0 + 30, z], [x0 - 2, M.Y_AX + r0 + 32.3, z], [M.SOCK_X0 + 1.4, M.Y_AX + r0 + 30, z], [M.SOCK_X0 + 1.4, M.Y_AX + r0 + 14, z]], float) + d
        end = np.array([[M.SOCK_X0 + 1.2, M.Y_AX + M.YR_LID - 3, z], [M.SOCK_X0 - 4, M.Y_AX + M.YR_LID - 5, z + (k - 1)], [M.SOCK_X0 - 9, M.Y_AX + 19, M.Z_AX + (k - 1) * 3]], float)
        out.append((tube(np.vstack([pts, end]), 0.75, 8), c, 0.2))
    return out

def render(M, body, lid, feel, s, d):
    V3 = dict(M=M, body=body, lid=lid, s=s, d=d)
    cons = console_meshes(M)
    pack = [(phys(body), C_BODY, 0.18), (phys(lid), C_LID, 0.22)]
    P = lambda lst: [(phys(m), c, sh) for m, c, sh in lst]
    allpts = np.vstack([m.vertices for m, _, _ in cons])
    zt = M.Z_AX + M.ZR_TOP

    # 1. hero, clean side ---------------------------------------------------------------------------------
    cam = Cam((0.50, 0.62, -0.60)).fit(allpts, (30, 250, W - 30, H - 120))
    img = picture(cam, cons + pack + P(battery_meshes(M)))
    dr = header(img, 'Backpack v3', ['Battery bar with the ESP32 standing on edge beside it.', 'Ends 70 mm down: fingers and AA door get bare console.'])
    note(dr, (60, 300), 'push-out hole\nfor the battery', lead=cam.d((M.X0, M.Y_AX, M.Z_AX)))
    note(dr, (330, 235), 'thumbnail notches', lead=cam.d((M.SCOOP_X[0], M.Y_AX + 6, zt)), f=font(25))
    note(dr, (40, 585), 'ESP32 USB port\n(re-flash, debug)', lead=cam.d((M.X0, M.Y_AX + M.USB_YR, M.Z_AX)))
    note(dr, (700, 250), 'lid: push 2 mm down\nto open, no screws', lead=cam.d((14, M.Y_AX + 21, zt)))
    note(dr, (760, 705), 'LED grille +\nBOOT / EN slots', lead=cam.d((M.LED_X, M.Y_AX + M.YR_FACE, M.Z_AX - 2)))
    note(dr, (60, 1090), f'underside cut from the\nlaser scan: {M.CLEAR} mm air,\nwraps the shoulders', lead=cam.d((M.X0 + 1.5, M.Y_AX + 6, -3.6)))
    note(dr, (640, 1240), f'bare back from here down:\n{133.5 - (M.Y_AX + M.YR_FACE + M.TOE_L):.0f} mm for the hand, AA door free', lead=cam.d((0, 96, 1.3 - M.VELCRO)))
    save(img, 'backpack3-hero-clean.png')

    # 2. hero, link side ----------------------------------------------------------------------------------
    link = link_meshes(M, s)
    plug = plug_meshes(M)
    pts2 = np.vstack([allpts] + [pp(m.vertices) for m, _, _ in link])
    cam = Cam((-0.52, 0.60, -0.60)).fit(pts2, (20, 250, W - 20, H - 120))
    img = picture(cam, cons + pack + P(battery_meshes(M) + plug + link + wires(M)))
    dr = header(img, 'Link-port side', ['One USB-C plug, hard-wired pigtail, nothing coiled.', 'The plug lies along the back under a low fin.'])
    note(dr, (840, 290), 'battery slides out\nthis end (plug first)', lead=cam.d((M.XE, M.Y_AX - 3, M.Z_AX + 3)))
    note(dr, (60, 285), 'PARTY PRINT\ndebossed, pixel font', lead=cam.d((-18, M.Y_AX + 15, zt)))
    note(dr, (40, 760), 'fin over the USB-C plug:\npart of the lid, open\nunderneath', lead=cam.d((M.FIN_X0, M.Y_AX + 40, M.Z_AX + 2)))
    note(dr, (640, 1075), 'link cable enters\nunder the plug', lead=cam.d((M.XE + 2, M.Y_AX + M.LINK_YR, M.LINK_Z)))
    note(dr, (850, 1240), 'Game Boy link plug\n(in the link port)', lead=cam.d((M.HALF_W + 20, 33, -M.H_FLAT - M.VELCRO + 8)))
    note(dr, (60, 1240), 'AA battery door:\nclear of the pod', lead=cam.d((-6, 95, 1.3 - M.VELCRO)))
    save(img, 'backpack3-hero-link.png')

    # 3. back view with hand zones -------------------------------------------------------------------------
    cam = Cam((0, 0, -1), up=(0, 1, 0)).fit(pts2, (40, 215, W - 40, H - 60))
    base = picture(cam, cons + pack + P(battery_meshes(M) + plug + link))
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    rect = lambda x0, y0, x1, y1: [cam.d((x0, y0, 0)), cam.d((x1, y1, 0))]
    yb = M.Y_AX + M.YR_FACE + M.TOE_L
    od.rounded_rectangle(rect(-M.HALF_W + 1, yb + 1, M.FIN_X0 - 1.5, 132), 26, fill=(0, 184, 148, 70), outline=(0, 140, 112, 255), width=4)
    od.rounded_rectangle(rect(M.FIN_X0 - 0.5, M.Y_AX + M.YR_FIN + 1, M.HALF_W - 1, 132), 18, fill=(0, 184, 148, 70), outline=(0, 140, 112, 255), width=4)
    od.rounded_rectangle(rect(-M.HALF_W + 1, M.Y_AX + M.YR_FACE - 9, M.FIN_X0 - 1.5, yb - 0.3), 12, fill=(255, 205, 60, 95), outline=(190, 140, 0, 255), width=4)
    img = Image.alpha_composite(base.convert('RGBA'), ov).convert('RGB')
    dr = header(img, 'Back view: where hands go', 'Looking at the back, top edge up. Link port is on the right.')
    a, b = rect(*M.DOOR[:1], M.DOOR[2], M.DOOR[1], M.DOOR[3])
    for k in range(0, int(b[0] - a[0]), 26):
        dr.line([(a[0] + k, a[1]), (min(a[0] + k + 14, b[0]), a[1])], fill=INK, width=3); dr.line([(a[0] + k, b[1]), (min(a[0] + k + 14, b[0]), b[1])], fill=INK, width=3)
    for k in range(0, int(b[1] - a[1]), 26):
        dr.line([(a[0], a[1] + k), (a[0], min(a[1] + k + 14, b[1]))], fill=INK, width=3); dr.line([(b[0], a[1] + k), (b[0], min(a[1] + k + 14, b[1]))], fill=INK, width=3)
    note(dr, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 60), 'AA battery door (dashed):\nonly the fin edge overlaps it', anchor='c')
    note(dr, ((a[0] + b[0]) / 2 - 40, b[1] - 105), f'green: bare console, {133.5 - yb:.0f} mm\nmiddle, ring, little fingers', anchor='c')
    note(dr, (70, cam.d((0, M.Y_AX + 16, 0))[1] - 40), 'yellow: index fingers hook\nagainst the lid face and cove', lead=cam.d((-20, M.Y_AX + M.YR_FACE + 0.5, 0)))
    note(dr, (cam.d((M.HALF_W, 0, 0))[0] + 12, cam.d((0, 78, 0))[1]), 'fin\n(plug)', lead=cam.d((M.PORT_X, 80, 0)), f=font(25))
    note(dr, (40, 240), 'cartridge / Game Boy Camera:\nnothing above the bar', lead=cam.d((-10, 14, 0)), f=font(25))
    save(img, 'backpack3-back.png')

    # 4. exploded / loaded ---------------------------------------------------------------------------------
    dl, db, dbd, dp = (0, 0, 70), (52, 0, 0), (0, 0, 34), (0, 15, 0)
    ex = [(phys(body), C_BODY, 0.18), (phys(moved(lid, dl)), C_LID, 0.22)] + P(battery_meshes(M, db) + board_meshes(M, dbd) + plug_meshes(M, dp) + wires(M, dp))
    sp = moved(s['splice'], dbd); ex.append((phys(sp), C_SPLICE, 0.2))
    lk = tube([[M.XE + 40, M.Y_AX + 34, 6], [M.XE + 22, M.Y_AX + 20, M.LINK_Z + 2], [M.XE + 6, M.Y_AX + M.LINK_YR, M.LINK_Z], [M.SOCK_X0 - 3, M.Y_AX + M.LINK_YR, M.LINK_Z]], M.LINK_D / 2)
    ex.append((phys(lk), C_LINK, 0.2))
    ptsx = np.vstack([m.vertices for m, _, _ in ex])
    cam = Cam((-0.50, 0.58, -0.64)).fit(ptsx, (150, 200, W - 40, H - 150))
    img = picture(cam, ex)
    dr = header(img, 'What goes where', 'Two printed parts. Shown pulled apart.')
    note(dr, (760, 215), 'LID\nroof + face + fin', lead=cam.d((10, M.Y_AX + 14, zt + dl[2])), f=font(28, True))
    note(dr, (30, 520), 'ESP32 on edge:\npins face the bar,\nUSB at the far end', lead=cam.d((M.PK_X0 + 12, M.Y_AX + M.YR_PIN + 10.5, M.Z_AX + dbd[2])))
    note(dr, (790, 520), 'splice +\nresistors', lead=cam.d((26, M.Y_AX + 20, M.Z_AX + 9 + dbd[2])))
    note(dr, (800, 800), 'battery: grips in\nthe bore, port faces\ndown the console', lead=cam.d((M.BAT_X1 + db[0] - 20, M.Y_AX - 5, M.Z_AX + 11)))
    note(dr, (420, 1330), 'USB-C plug + pigtail: 5 V red,\nGND black, CC white', lead=cam.d((M.PORT_X, M.Y_AX + 32 + dp[1], M.Z_AX + 6)))
    note(dr, (790, 1180), 'link cable; zip tie\ninside as a stop', lead=cam.d((M.XE + 24, M.Y_AX + 22, M.LINK_Z + 3)))
    note(dr, (30, 880), 'BODY\nbar + contoured floor\n+ board pocket', lead=cam.d((M.X0, M.Y_AX + 19, 7)), f=font(28, True))
    save(img, 'backpack3-exploded.png')

    profile(**V3)
    thickness(**V3)
    wiring(M)
    asprinted(M, body, lid, feel)

# ---- 2D section drawings ---------------------------------------------------------------------------------------
def section_x(M, meshes, x):
    """Outlines of meshes cut at design x, as lists of (y, z) rings."""
    rings = []
    for m in meshes:
        man = M.to_manifold(trimesh.Trimesh(m.vertices[:, [1, 2, 0]], m.faces, process=False))       # (y, z, x): a proper rotation
        rings.append([np.array(p) for p in man.slice(x).to_polygons()])
    return rings

def section_y(M, meshes, y):
    rings = []
    for m in meshes:
        man = M.to_manifold(trimesh.Trimesh(m.vertices[:, [2, 0, 1]], m.faces, process=False))       # (z, x, y)
        rings.append([np.array(p)[:, ::-1] for p in man.slice(y).to_polygons()])                      # -> (x, z)
    return rings

def fill_rings(img, rings, col, T, outline=INK):
    """Even-odd fill of a set of rings (holes come out right)."""
    if not rings:
        return
    mask = Image.new('L', img.size, 0)
    for r in rings:
        m2 = Image.new('L', img.size, 0)
        ImageDraw.Draw(m2).polygon([T(p) for p in r], fill=255)
        mask = Image.fromarray(np.bitwise_xor(np.asarray(mask), np.asarray(m2)))
    img.paste(Image.new('RGB', img.size, col), (0, 0), mask)
    d = ImageDraw.Draw(img)
    for r in rings:
        d.line([T(p) for p in r] + [T(r[0])], fill=outline, width=2)

def profile(M, body, lid, s, d):
    img = canvas()
    g = d['gap']
    gmin = np.nanmin(g[d['foot'] & ~d['padface'] & (np.abs(M.XSP)[None, :] < 31) & (M.YS[:, None] < M.Y_AX + M.YR_LID)])
    dr = header(img, 'The underside follows the scan', ['Cuts through the pack on the laser-scanned console (lilac).',
                                                       f'Air under the floor: {gmin:.2f} mm at its tightest, on 3 mm velcro.'])
    sc = 12.5
    zl = -M.H_FLAT - M.VELCRO
    import backpack_v2 as v2
    v2b, v2l = v2.build_body(), v2.build_lid()
    def panel(x, top, title, ghosts):
        y0, y1, zlo, zhi = 20.0, 110.0, -7.0, 32.0
        T = lambda p: (38 + (p[0] - y0) * sc, top + (zhi - p[1]) * sc)
        dq = ImageDraw.Draw(img)
        dq.text((48, top - 50), title, fill=INK, font=font(29, True))
        col = M.HMAP[:, M.ci(x)] - M.H_FLAT - M.VELCRO
        ys = M.YS
        ok = (ys >= y0) & (ys <= y1)
        cz = np.where(np.isfinite(col), col, zlo)
        poly = [T((yy, max(zz, zlo))) for yy, zz in zip(ys[ok], cz[ok])] + [T((y1, zlo)), T((y0, zlo))]
        dq.polygon(poly, fill=C_CONS)
        dq.line(poly[:ok.sum()], fill=INK, width=3)
        if ghosts:
            for rs in section_x(M, [v2b, v2l], x):
                for r in rs:
                    r = np.vstack([r, r[:1]])
                    for a, b in zip(r[:-1], r[1:]):
                        if a[0] > M.Y_AX + M.YR_FACE + 1.5 and b[0] > M.Y_AX + M.YR_FACE + 1.5:
                            dq.line([T(a), T(b)], fill=S2, width=3)
        pa, pb = T((M.Y_AX - M.R_OUT, 0)), T((M.PAD[3], -M.VELCRO))
        if abs(x) < M.PAD[1]:
            dq.rectangle([pa, pb], fill=(232, 226, 205))
            for k in range(int(pa[0]), int(pb[0]) - 8, 12):
                dq.line([(k, pb[1]), (k + 10, pa[1])], fill=(170, 160, 120), width=2)
        parts = [body, lid, s['battery'], s['board'], s['plug_a'], s['splice']]
        cols = [C_BODY, C_LID, C_BATT, C_PCB, C_PLUG, C_SPLICE]
        for rs, c in zip(section_x(M, parts, x), cols):
            fill_rings(img, rs, c, T)
        dq = ImageDraw.Draw(img)
        for yy in range(30, 111, 10):
            p = T((yy, zlo))
            dq.line([p, (p[0], p[1] + 10)], fill=INK2, width=2)
            dq.text((p[0] - 14, p[1] + 13), str(yy), fill=INK2, font=font(22))
        return T, dq
    T, dq = panel(0.0, 290, 'Centre line, seen from the power-switch side', True)
    note(dq, (50, T((0, -3.9))[1]), 'velcro, 3 mm', lead=T((40, -1.5)), f=font(23))
    note(dq, (T((30, 0))[0], T((0, 29))[1]), 'battery', f=font(23), lead=T((36, 17)))
    note(dq, (T((72, 0))[0], T((0, 30.5))[1]), 'ESP32 on edge:\npins straddle the bar', f=font(23), lead=T((61.5, 20)))
    note(dq, (T((83, 0))[0], T((0, 18))[1]), 'v2 for comparison (orange):\nflat shelf, 1.5-5 mm of air', f=font(23), lead=T((88, 6.2)))
    note(dq, (T((73, 0))[0], T((0, -3.2))[1]), f'floor and toe follow the rise', lead=T((67.5, -1.0)), f=font(23))
    dq.text((T((84, 0))[0], T((0, -7))[1] + 13 + 30), 'mm down from the top edge', fill=INK2, font=font(22))
    T, dq = panel(M.PORT_X, 925, f'Through the plug, {M.HALF_W - M.PORT_X:.1f} mm in from the link-side edge', False)
    note(dq, (T((74, 0))[0], T((0, 31))[1]), 'fin: a roof over the plug,\nnothing underneath it', lead=T((78, M.Z_AX + 7.5)), f=font(23))
    note(dq, (T((92, 0))[0], T((0, 12))[1]), 'USB-C plug\n(30 mm)', lead=T((80, M.Z_AX)), f=font(23))
    note(dq, (T((52, 0))[0], T((0, -1.0))[1]), 'here the back rolls off to the side:\nthe skirt goes down with it', lead=T((46, -4.4)), f=font(23))
    save(img, 'backpack3-profile.png')

def thickness(M, body, lid, s, d):
    img = canvas()
    dr = header(img, 'How thick is it in the hand?', ['Console + pack, front to back, down the length of the console.', 'Grey = bare console. Lower and shorter is better.'])
    lx = 96
    for nm, c in (('v1 (first brick)', S1), ('v2 (bar + shelf, with its cable)', S2), ('v3', S3)):
        dr.line([(lx, 236), (lx + 46, 236)], fill=c, width=7)
        dr.text((lx + 56, 219), nm, fill=INK, font=font(25)); lx += 86 + dr.textlength(nm, font=font(25))
    panels = [(0, 'Down the centre (the power-switch side is the same)'), (25, 'Link-port side, 14 mm in from the edge')]
    ml, pw, ph = 96, 1040, 400
    ys = M.YS; ok = ys >= 20
    def clean(a):
        a = np.array(a, float); bad = ~np.isfinite(a)
        a[bad] = np.interp(ys[bad], ys[~bad], a[~bad]); return a
    for n, (x, title) in enumerate(panels):
        top = 350 + n * 580
        Q = lambda y, t: (ml + (y - 20) / 113.5 * pw, top + ph - t / 60 * ph)
        dr.text((ml - 40, top - 62), title, fill=INK, font=font(29, True))
        for t in range(0, 61, 10):
            dr.line([Q(20, t), Q(133.5, t)], fill=(222, 221, 216), width=2)
            dr.text((Q(20, t)[0] - 14 - dr.textlength(str(t), font=font(24)), Q(20, t)[1] - 14), str(t), fill=INK2, font=font(24))
        for y in range(20, 131, 20):
            dr.text((Q(y, 0)[0] - 14, top + ph + 10), str(y), fill=INK2, font=font(24))
        cons = clean(d['cons_t'][x])
        dr.polygon([Q(y, t) for y, t in zip(ys[ok], cons[ok])] + [Q(133.5, 0), Q(20, 0)], fill=(206, 205, 200))
        v1 = np.where((ys > M.V1_Y[0]) & (ys < M.V1_Y[1]), M.V1_TOTAL, cons)
        p2, p3 = clean(d['prof2c'][x]), clean(d['prof'][x])
        for arr, c, wd in ((v1, S1, 4), (p2, S2, 4), (p3, S3, 7)):
            dr.line([Q(y, t) for y, t in zip(ys[ok], arr[ok])], fill=c, width=wd, joint='curve')
        r = slice(M.rj(M.V1_Y[0]), M.rj(M.V1_Y[1]))
        note(dr, Q(103, 55), f'v1: {M.V1_TOTAL} to y 128', f=font(24), box=False)
        note(dr, Q(104, 49), f'v2: {np.nanmax(p2):.1f} max,\npack to y 100', f=font(24), box=False)
        note(dr, Q(71, 35.5), f'v3: {np.nanmax(p3):.1f} max, ends at y {M.Y_AX + M.YR_FACE + M.TOE_L:.0f}', f=font(25, True), box=False)
        dr.text((Q(84, 0)[0], Q(0, 12)[1]), 'bare console', fill=INK2, font=font(24))
        dr.text((ml, top + ph + 48), f'Average over y 27.5-127.6:   v1 {M.V1_TOTAL}    v2 {np.nanmean(p2[r]):.1f}    v3 {np.nanmean(p3[r]):.1f}    bare {np.nanmean(cons[r]):.1f} mm',
                fill=INK, font=font(25))
    dr.text((ml, H - 56), 'Across: mm down from the top edge of the console. Up: thickness in mm.', fill=INK2, font=font(23))
    save(img, 'backpack3-thickness.png')

def wiring(M):
    img = canvas()
    dr = header(img, 'Wiring (Game Boy side)', ['ESP32 pins as in firmware-gb/src/config.h.', 'Buzz out every wire first: cable colours are not standard.'])
    fb, fs = font(27, True), font(23)
    ex0, ex1, bx = 820, 1140, 50
    def esp(top, rows, pitch):
        ys = {name: top + 86 + k * pitch for k, name in enumerate(rows)}
        dr.rounded_rectangle([ex0, top, ex1, max(ys.values()) + 54], 16, fill=(225, 233, 245), outline=C_PCB, width=4)
        dr.text((ex0 + 24, top + 12), 'ESP32', fill=INK, font=fb)
        for name, y in ys.items():
            dr.rounded_rectangle([ex0 - 14, y - 16, ex0 + 14, y + 16], 6, fill=C_PIN, outline=INK, width=2)
            dr.text((ex0 + 30, y - 18), name, fill=INK, font=fb)
        return ys
    def src(top, bottom, text, fill, outline):
        dr.rounded_rectangle([bx, top, bx + 200, bottom], 16, fill=fill, outline=outline, width=4)
        dr.text((bx + 16, top + 12), text, fill=INK, font=fb)
    def wire(x0, y0, x1, y1, col, label=None):
        dr.line([(x0, y0), (x1, y1)], fill=INK, width=9); dr.line([(x0, y0), (x1, y1)], fill=col, width=5)
        if label:
            dr.text((x0 + 10, y0 - 38), label, fill=INK, font=fs)
    def resistor(xc, yc, val, vertical=False):
        w2, h2 = (20, 30) if vertical else (62, 22)
        dr.rounded_rectangle([xc - w2, yc - h2, xc + w2, yc + h2], 7, fill=(238, 222, 180), outline=INK, width=3)
        if vertical:
            dr.text((xc + 32, yc - 18), val, fill=INK, font=fb)
        else:
            dr.text((xc - dr.textlength(val, font=fb) / 2, yc - 19), val, fill=INK, font=fb)
    def dot(x, y):
        dr.ellipse([x - 9, y - 9, x + 9, y + 9], fill=INK)
    def gnd(x, y):
        for k, w_ in enumerate((24, 15, 6)):
            dr.line([(x - w_, y + k * 9), (x + w_, y + k * 9)], fill=INK, width=4)
    BLK = (45, 45, 48)
    # 1. power pigtail
    top = 250
    dr.text((48, top), '1  Power pigtail', fill=INK, font=font(31, True))
    dr.text((290, top + 6), 'cut USB-C cable, about 10 cm, plug end kept', fill=INK2, font=fs)
    p = esp(top + 60, ['5V / VIN', 'GND'], 90)
    ycc = p['GND'] + 100
    src(top + 60, ycc + 44, 'battery\nUSB-C plug', (233, 240, 215), (90, 130, 20))
    wire(bx + 200, p['5V / VIN'], ex0 - 14, p['5V / VIN'], C_RED, 'VBUS  (often red)')
    yv = p['5V / VIN']
    dr.polygon([(600, yv - 20), (600, yv + 20), (636, yv)], fill=(235, 235, 235), outline=INK); dr.line([(636, yv - 20), (636, yv + 20)], fill=INK, width=5)
    dr.text((520, yv - 62), 'optional Schottky (1N5817)', fill=INK, font=fs)
    wire(bx + 200, p['GND'], ex0 - 14, p['GND'], BLK, 'GND  (often black, plus the bare shield)')
    wire(bx + 200, ycc, 740, ycc, (250, 250, 250), 'CC  (find it with the meter)')
    wire(740, ycc, 740, p['GND'], BLK)
    resistor(650, ycc, '5.1 k'); dot(740, p['GND'])
    dr.text((50, ycc + 64), '5.1 k from CC to GND tells the battery a device is plugged in, so it switches\n5 V on. Two 10 k in parallel (5 k) is fine. Other wires (D+, D-): cut short, insulate.\nThe diode lets you flash with the battery connected; leave it out if the 5V pin then reads under 4.6 V.',
            fill=INK2, font=fs)
    # 2. link cable
    top = 760
    dr.text((48, top), '2  Link cable', fill=INK, font=font(31, True))
    dr.text((250, top + 6), 'cut Game Boy link cable (the pack plays the printer)', fill=INK2, font=fs)
    p = esp(top + 60, ['GPIO 18', 'GPIO 23', 'GPIO 19', 'GND'], 118)
    y5 = p['GND'] + 96
    src(top + 60, y5 + 40, 'Game Boy\nlink plug', (228, 225, 236), (110, 100, 140))
    for name, pin, colr in (('clock, SCK  (5 V)', 'GPIO 18', (90, 160, 90)), ('serial out, SOUT  (5 V)', 'GPIO 23', (230, 150, 40))):
        y = p[pin]
        wire(bx + 200, y, ex0 - 14, y, colr, name)
        resistor(560, y, '10 k')
        dot(710, y)
        dr.line([(710, y), (710, y + 82)], fill=INK, width=4)
        resistor(710, y + 44, '20 k', vertical=True)
        gnd(710, y + 82)
    wire(bx + 200, p['GPIO 19'], ex0 - 14, p['GPIO 19'], (80, 140, 220), 'serial in, SIN  (3.3 V out)')
    resistor(560, p['GPIO 19'], '1 k')
    wire(bx + 200, p['GND'], ex0 - 14, p['GND'], BLK, 'ground  (and both 20 k legs)')
    wire(bx + 200, y5, 540, y5, C_RED, '5 V wire and any spare')
    dr.line([(540, y5 - 18), (540, y5 + 18)], fill=INK, width=7)
    dr.text((560, y5 - 19), 'NOT connected: tape off', fill=INK, font=fb)
    dr.text((50, y5 + 62), 'The two 5 V lines each get 10 k in series, then 20 k from the ESP32 pin to ground\n(5 V becomes 3.3 V). 1 k on GPIO 19 protects both sides if the data wires are swapped.\n'
            'Never join the cable\'s 5 V wire to the ESP32. Six resistors in all, in the splice.', fill=INK2, font=fs)
    save(img, 'backpack3-wiring.png')

def asprinted(M, body, lid, feel):
    pb, _ = M.to_bed(body, M.R_BODY); pl, _ = M.to_bed(lid, M.R_LID); pf, _ = M.to_bed(feel, M.R_LID)
    pl.apply_translation((58, 0, 0)); pf.apply_translation((112, -8, 0))
    bed = trimesh.creation.box(bounds=[[-12, -22, -1.2], [160, 62, 0]])
    items = [(bed, (214, 212, 205), 0.0), (pb, C_BODY, 0.18), (pl, C_LID, 0.22), (pf, (200, 190, 120), 0.15)]
    cam = Cam((0.42, 0.62, -0.55)).fit(np.vstack([m.vertices for m, _, _ in items]), (20, 330, W - 20, H - 160))
    img = picture(cam, items)
    dr = header(img, 'As printed', ['All three stand on end, as exported. Lid and feel test:', 'support under the fin wall only. Not mirrored.'])
    px = lambda p: tuple(cam.xy(np.array(p, float))[0])
    note(dr, (50, 300), 'BODY on its power-switch end\n(round bore prints true)', lead=px(pb.centroid + [0, 0, 30]))
    note(dr, (430, 1240), 'LID on its link-port end, fin on\nthe bed: brim + support in the fin', lead=px(pl.centroid + [0, 0, 5]))
    note(dr, (690, 420), 'FEEL TEST: outer shape,\nreal underside, one piece', lead=px(pf.centroid + [0, 0, 30]))
    save(img, 'backpack3-print.png')
