"""Pictures for the fit check. Run after fitcheck.py:  .venv/bin/python -I enclosure/fitcheck_images.py <scratch>
Writes enclosure/fitcheck-back-heightmap.png, fitcheck-gap-map.png, fitcheck-silhouettes.png.
Everything is drawn looking at the BACK of the console with its top edge up, so +X (link port side) is on the right."""
import sys, os, json
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fitcheck_surface import G, X0, Y0G, NX, NY, grid_xy
import backpack as bp

S = sys.argv[1]
np.seterr(all='ignore')
F = np.load(S + '/fit.npz')
h, source, U, T, gap, pad, P, door = F['h'], F['source'], F['U'], F['T'], F['gap'], F['pad'], F['P'], F['door']
H_FLAT = float(F['H_FLAT'])
PORTS = json.load(open(S + '/ports.json'))
XS, YS = grid_xy()
VEL = bp.VELCRO

def font(sz):
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()
F11, F13, F16 = font(11), font(13), font(17)
BLACK, WHITE = (0, 0, 0), (255, 255, 255)

def cmap(stops):
    xs = np.array([s[0] for s in stops], float)
    cs = np.array([s[1] for s in stops], float)
    def f(v):
        v = np.asarray(v, float)
        return np.stack([np.interp(v, xs, cs[:, k]) for k in range(3)], -1).astype(np.uint8)
    return f
VIRIDIS = [(0.0, (68, 1, 84)), (0.25, (59, 82, 139)), (0.5, (33, 145, 140)), (0.75, (94, 201, 98)), (1.0, (253, 231, 37))]
DIVERGE = [(0.0, (33, 60, 160)), (0.25, (120, 170, 225)), (0.5, (245, 245, 245)), (0.75, (240, 150, 110)), (1.0, (170, 25, 30))]
GAPMAP = [(0.0, (150, 0, 30)), (0.12, (235, 80, 50)), (0.25, (250, 190, 90)), (0.375, (245, 245, 200)), (0.6, (120, 190, 210)), (1.0, (30, 60, 130))]

def fill_nan(a, n=6):
    a = a.copy()
    for _ in range(n):
        m = ~np.isfinite(a)
        if not m.any():
            break
        p = np.pad(a, 1, constant_values=np.nan)
        nb = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        a[m] = np.nanmean(nb, axis=0)[m]
    return a

class Panel:
    """A plan-view panel of the 0.5 mm grid (or a window of it) at `s` px/mm with mm axes."""
    def __init__(self, img, ox, oy, s, xr=(-40.0, 40.0), yr=(0.0, 134.0)):
        self.img, self.d, self.ox, self.oy, self.s, self.xr, self.yr = img, ImageDraw.Draw(img), ox, oy, s, xr, yr
        self.w, self.hgt = int((xr[1] - xr[0]) * s), int((yr[1] - yr[0]) * s)
    def px(self, X, Y):
        return self.ox + (X - self.xr[0]) * self.s, self.oy + (Y - self.yr[0]) * self.s
    def up(self, a, nearest=False):
        i0, i1 = int(round((self.xr[0] - X0) / G)), int(round((self.xr[1] - X0) / G))
        j0, j1 = int(round((self.yr[0] - Y0G) / G)), int(round((self.yr[1] - Y0G) / G))
        sub = np.asarray(a[j0:j1, i0:i1], np.float32)
        im = Image.fromarray(sub, 'F').resize((self.w, self.hgt), Image.NEAREST if nearest else Image.BILINEAR)
        return np.asarray(im)
    def field(self, a, lo, hi, stops, nodata=(255, 255, 255)):
        valid = self.up(np.isfinite(a).astype(np.float32), True) > 0.5
        f = self.up(fill_nan(a))
        rgb = cmap(stops)(np.clip((f - lo) / (hi - lo), 0, 1))
        rgb[~valid] = nodata
        self.img.paste(Image.fromarray(rgb), (self.ox, self.oy))
        self.f, self.valid = f, valid
    def contours(self, levels, color=(30, 30, 30), labels=(), fmt='{:g}', lab_color=BLACK):
        arr = np.asarray(self.img).copy()
        sub = arr[self.oy:self.oy + self.hgt, self.ox:self.ox + self.w]
        placed = []
        todo = []
        for L in levels:
            b = self.f >= L
            e = np.zeros_like(b)
            e[:, 1:] |= (b[:, 1:] != b[:, :-1]) & self.valid[:, 1:] & self.valid[:, :-1]
            e[1:, :] |= (b[1:, :] != b[:-1, :]) & self.valid[1:, :] & self.valid[:-1, :]
            sub[e] = color
            jj, ii = np.where(e)
            for (ax, ay) in labels:
                if not len(jj):
                    continue
                tx, ty = (ax - self.xr[0]) * self.s, (ay - self.yr[0]) * self.s
                d2 = (ii - tx) ** 2 + (jj - ty) ** 2
                k = int(np.argmin(d2))
                if d2[k] > (5 * self.s) ** 2:
                    continue
                todo.append((d2[k], ii[k], jj[k], fmt.format(L)))
        self.img.paste(Image.fromarray(arr))
        self.d = ImageDraw.Draw(self.img)
        for _, x, y, txt in sorted(todo):
            if any(abs(x - px_) < 30 and abs(y - py_) < 13 for px_, py_ in placed):
                continue
            placed.append((x, y))
            tw = self.d.textlength(txt, font=F11)
            X_, Y_ = self.ox + x - tw / 2, self.oy + y - 6
            self.d.rectangle([X_ - 2, Y_, X_ + tw + 1, Y_ + 12], fill=(255, 255, 255))
            self.d.text((X_, Y_), txt, fill=lab_color, font=F11)
    def axes(self, title, xstep=10, ystep=10):
        d = self.d
        d.rectangle([self.ox - 1, self.oy - 1, self.ox + self.w, self.oy + self.hgt], outline=BLACK)
        for X in np.arange(np.ceil(self.xr[0] / xstep) * xstep, self.xr[1] + 0.01, xstep):
            x, y = self.px(X, self.yr[0])
            d.line([x, y - 5, x, y], fill=BLACK)
            t = f'{X:g}'
            d.text((x - d.textlength(t, font=F11) / 2, y - 18), t, fill=BLACK, font=F11)
        for Y in np.arange(np.ceil(self.yr[0] / ystep) * ystep, self.yr[1] + 0.01, ystep):
            x, y = self.px(self.xr[0], Y)
            d.line([x - 5, y, x, y], fill=BLACK)
            t = f'{Y:g}'
            d.text((x - 8 - d.textlength(t, font=F11), y - 6), t, fill=BLACK, font=F11)
        d.text((self.ox, self.oy - 52), title, fill=BLACK, font=F13)
        d.text((self.ox, self.oy - 34), 'X mm (0 = centre, + = link-port side)', fill=(90, 90, 90), font=F11)
        d.text((self.ox - 44, self.oy + self.hgt + 6), 'Y = mm down from the top edge', fill=(90, 90, 90), font=F11)
        # 10 mm scale bar
        x, y = self.ox + self.w - 10 * self.s - 8, self.oy + self.hgt + 10
        d.line([x, y, x + 10 * self.s, y], fill=BLACK, width=3)
        d.text((x - 44, y - 6), '10 mm', fill=BLACK, font=F11)
    def poly(self, pts, **kw):
        self.d.line([self.px(*p) for p in pts], **kw)
    def dashed(self, pts, color, width=2, dash=6):
        for a, b in zip(pts[:-1], pts[1:]):
            (x0, y0), (x1, y1) = self.px(*a), self.px(*b)
            n = max(int(np.hypot(x1 - x0, y1 - y0) / dash), 1)
            for k in range(0, n, 2):
                t0, t1 = k / n, min((k + 1) / n, 1)
                self.d.line([x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0, x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1], fill=color, width=width)
    def mask_outline(self, m, color, width=2):
        """Outline of a boolean grid mask."""
        up = self.up(m.astype(np.float32), True) > 0.5
        e = np.zeros_like(up)
        e[:, 1:] |= up[:, 1:] != up[:, :-1]
        e[1:, :] |= up[1:, :] != up[:-1, :]
        if width > 1:
            e2 = e.copy(); e2[:, 1:] |= e[:, :-1]; e2[1:, :] |= e[:-1, :]; e = e2
        arr = np.asarray(self.img).copy()
        arr[self.oy:self.oy + self.hgt, self.ox:self.ox + self.w][e] = color
        self.img.paste(Image.fromarray(arr))
        self.d = ImageDraw.Draw(self.img)
    def note(self, X, Y, txt, color=BLACK, anchor='l', bg=None, f=None):
        f = f or F11
        x, y = self.px(X, Y)
        tw = self.d.textlength(txt, font=f)
        if anchor == 'c':
            x -= tw / 2
        elif anchor == 'r':
            x -= tw
        if bg:
            self.d.rectangle([x - 2, y - 1, x + tw + 2, y + 12], fill=bg)
        self.d.text((x, y), txt, fill=color, font=f)

def colorbar(img, x, y, hgt, lo, hi, stops, ticks, label, fmt='{:g}'):
    d = ImageDraw.Draw(img)
    col = cmap(stops)(np.linspace(1, 0, hgt))[:, None, :].repeat(16, 1)
    img.paste(Image.fromarray(col), (x, y))
    d.rectangle([x - 1, y - 1, x + 16, y + hgt], outline=BLACK)
    for t in ticks:
        yy = y + hgt - (t - lo) / (hi - lo) * hgt
        d.line([x + 16, yy, x + 21, yy], fill=BLACK)
        d.text((x + 24, yy - 6), fmt.format(t), fill=BLACK, font=F11)
    d.text((x - 4, y - 18), label, fill=BLACK, font=F11)

door_box = (-30.0, 30.0, 73.0)
def side_marks(p):
    """Mark the side-wall openings on a plan panel."""
    for name, sg in (('link port', 1), ('volume wheel', 1), ('power switch', -1), ('strap hole', 1)):
        q = PORTS['ports'][name]
        xe = sg * 39.6
        p.d.line([p.px(xe, q['y0']), p.px(xe, q['y1'])], fill=(200, 0, 160), width=5)
        if sg > 0:
            p.note(40.6, (q['y0'] + q['y1']) / 2 - 1, name, (200, 0, 160))
        else:
            p.note(-40.8, (q['y0'] + q['y1']) / 2 - 1, name, (200, 0, 160), 'r')

# ====================================================================================================
# 1. back surface height map
# ====================================================================================================
s = 6
W, Hh = 1560, 1020
img = Image.new('RGB', (W, Hh), WHITE)
p1 = Panel(img, 110, 130, s)
p1.field(h, 2.0, 20.0, VIRIDIS, nodata=(255, 255, 255))
lab = [(8, 20), (8, 68), (8, 78), (8, 100), (8, 110), (8, 124), (-20, 128), (-34.5, 40), (34.5, 100), (-33, 90), (0, 3)]
p1.contours([4, 6, 8, 10, 12, 14, 16, 17, 18, 19], labels=lab)
p1.contours([H_FLAT + 0.3], color=(200, 30, 30))
p1.mask_outline(door, (255, 255, 255), 2)
p1.axes('Height above the shell seam plane, mm (contours every 2 mm, every 1 mm on the hump)')
p1.note(0, 86.5, 'BATTERY DOOR - ESTIMATED (inside the white outline)', WHITE, 'c', (60, 60, 60))
p1.note(0, 92.5, '(not in the scan; crest profile extruded across)', WHITE, 'c', (60, 60, 60))
p1.note(0, 40, f'flat: {H_FLAT:.1f} mm', BLACK, 'c', (255, 255, 255))
p1.note(0, 10, 'cartridge well 5.3 mm', WHITE, 'c')
p1.note(0, 23.2, 'cartridge slot (open)', BLACK, 'c')
p1.note(0, 61.0, f'red line = flat + 0.3 mm', (200, 30, 30), 'c', (255, 255, 255))
p1.note(0, 115.2, 'latch scoop', WHITE, 'c')
side_marks(p1)
colorbar(img, 30, 660, 240, 2, 20, VIRIDIS, [2, 5, 10, 15, 20], 'mm')

p2 = Panel(img, 800, 130, s)
dev = np.where(source > 0, h - H_FLAT, np.nan)
p2.field(dev, -0.6, 0.6, DIVERGE, nodata=(255, 255, 255))
over = p2.f > 0.6
under = p2.f < -0.6
arr = np.asarray(img).copy()
sub = arr[p2.oy:p2.oy + p2.hgt, p2.ox:p2.ox + p2.w]
sub[over & p2.valid] = (110, 15, 20)
sub[under & p2.valid] = (20, 30, 90)
img.paste(Image.fromarray(arr)); p2.d = ImageDraw.Draw(img)
p2.contours([-0.3, 0.3], color=(0, 0, 0), labels=[(-33.5, 34), (0, 63), (33.5, 50)], fmt='{:+g}')
p2.mask_outline(door, (255, 255, 255), 2)
p2.axes(f'Deviation from the flat level ({H_FLAT:.2f} mm), colour range +-0.6 mm; black lines = +-0.3 mm')
p2.note(0, 30, 'flat within +-0.1', BLACK, 'c')
p2.note(0, 34.6, 'label recess -0.15', BLACK, 'c')
p2.note(0, 51, 'large label recess -0.2 to -0.3', BLACK, 'c')
p2.note(0, 90, 'hump (> +0.6): door estimated', WHITE, 'c')
p2.note(0, 10, 'well (< -0.6)', WHITE, 'c')
p2.note(-33.5, 53.2, 'screw', BLACK, 'c', (255, 255, 255)); p2.note(-33.5, 62.6, 'pocket', BLACK, 'c', (255, 255, 255))
p2.note(33.5, 53.2, 'screw', BLACK, 'c', (255, 255, 255)); p2.note(33.5, 62.6, 'pocket', BLACK, 'c', (255, 255, 255))
side_marks(p2)
colorbar(img, 1330, 660, 240, -0.6, 0.6, DIVERGE, [-0.6, -0.3, 0, 0.3, 0.6], 'mm vs flat', '{:+g}')
d = ImageDraw.Draw(img)
d.text((30, 10), 'Game Boy Color back shell from the laser scan, looking at the back, top edge up. 0.5 mm grid.', fill=BLACK, font=F16)
d.text((30, 32), 'White = no surface (outside the outline, open cartridge slot, strap hole). Magenta bars = openings in the side walls.', fill=(60, 60, 60), font=F13)
img.save(os.path.join(HERE, 'fitcheck-back-heightmap.png'))

# ====================================================================================================
# 2. gap map
# ====================================================================================================
foot = np.isfinite(U)
W, Hh = 1560, 1040
img = Image.new('RGB', (W, Hh), WHITE)
p = Panel(img, 110, 130, s)
# grey console under-layer so the outline is visible where the backpack does not cover it
base = np.where(np.isfinite(h), 1.0, np.nan)
p.field(base, 0, 1, [(0, (225, 225, 225)), (1, (225, 225, 225))])
gf = Panel(img, 110, 130, s)
gf.field(gap, 0.0, 12.0, GAPMAP)
arr = np.asarray(img).copy()
tmp = Image.new('RGB', (W, Hh), WHITE); pt = Panel(tmp, 110, 130, s); pt.field(base, 0, 1, [(0, (225, 225, 225)), (1, (225, 225, 225))])
a0 = np.asarray(tmp)
subm = ~gf.valid
arr[gf.oy:gf.oy + gf.hgt, gf.ox:gf.ox + gf.w][subm] = a0[gf.oy:gf.oy + gf.hgt, gf.ox:gf.ox + gf.w][subm]
img.paste(Image.fromarray(arr)); gf.d = ImageDraw.Draw(img)
gf.contours([2.5, 3.5, 5, 8], labels=[(10, 70), (10, 78), (10, 85), (10, 96), (10, 104), (10, 110), (10, 118), (-34.5, 45), (36, 80)])
gf.mask_outline(foot, (0, 0, 0), 3)
gf.dashed([(-39.3, bp.PAD_Y1), (39.3, bp.PAD_Y1)], (0, 0, 0), 2)
gf.mask_outline(door, (90, 90, 90), 1)
gf.axes(f'Gap from the backpack underside to the console back, mm (as designed, on {VEL:g} mm velcro)')
jm, im = np.unravel_index(np.nanargmin(gap), gap.shape)
gmin = float(np.nanmin(gap))
x, y = gf.px(XS[im], YS[jm])
gf.d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=BLACK, width=2)
# the minimum runs along the whole crest line; say so
gf.note(0, YS[jm] - 4.6, f'minimum gap {gmin:.1f} mm along this crest line (Y {YS[jm]:.0f}), full width of the hump', BLACK, 'c', (255, 255, 255))
gf.note(0, 42, f'velcro pad: {VEL:g} mm nominal', BLACK, 'c', (255, 255, 255))
gf.note(0, 61.2, 'pad ends Y 60 (dashed); underside steps up 3.5 mm', BLACK, 'c', (255, 255, 255))
gf.note(-26, 111.5, 'thin grey outline: battery', (60, 60, 60), 'c')
gf.note(-26, 113.6, 'door (estimated surface)', (60, 60, 60), 'c')
gf.note(-26, 121, 'not covered', (60, 60, 60), 'c')
gf.note(0, 12, 'not covered (cartridge / camera)', (60, 60, 60), 'c')
side_marks(gf)
colorbar(img, 30, 660, 240, 0, 12, GAPMAP, [0, 2, 3, 4, 6, 8, 10, 12], 'gap mm')

# pad-zone detail: classification against velcro tolerance
z = 8
pz = Panel(img, 800, 130, z, xr=(-40.0, 40.0), yr=(24.0, 64.0))
cls = np.full(h.shape, np.nan)
padzone = foot & (YS[:, None] < bp.PAD_Y1)
dg = gap - VEL
cls[padzone & (np.abs(dg) <= 0.3)] = 0
cls[padzone & (np.abs(dg) > 0.3) & (np.abs(dg) <= 0.5)] = 1
cls[padzone & (dg > 0.5) & (dg <= 1.0)] = 2
cls[padzone & (dg > 1.0) & (dg <= 3.0)] = 3
cls[padzone & (dg > 3.0)] = 4
cls[padzone & ~np.isfinite(gap)] = 4
CL = [(60, 160, 80), (165, 215, 120), (250, 220, 90), (240, 150, 60), (200, 60, 50)]
valid = pz.up(np.isfinite(cls).astype(np.float32), True) > 0.5
ci_ = np.nan_to_num(pz.up(np.nan_to_num(cls), True)).astype(int)
rgb = np.array(CL, np.uint8)[ci_]
bg = pz.up(np.isfinite(h).astype(np.float32), True) > 0.5
rgb[~valid] = (255, 255, 255)
rgb[~valid & bg] = (225, 225, 225)
img.paste(Image.fromarray(rgb), (pz.ox, pz.oy)); pz.d = ImageDraw.Draw(img)
pz.mask_outline(pad, (0, 0, 0), 2)
pz.axes('Pad zone (Y 27.5-60), enlarged: how far the real surface is from the 3 mm velcro gap', 10, 5)
pz.note(0, 42, 'black outline = flat face of the pad (edges are rounded outside it)', BLACK, 'c', (255, 255, 255))
d = ImageDraw.Draw(img)
names = ['within +-0.3 mm of 3 mm', '0.3-0.5 mm off', 'gap 3.5-4 mm', 'gap 4-6 mm', 'gap > 6 mm or nothing underneath']
tot = padzone.sum()
yl = 130 + pz.hgt + 34
for k, nm in enumerate(names):
    d.rectangle([800, yl + k * 20, 816, yl + k * 20 + 14], fill=CL[k], outline=BLACK)
    n = int((cls == k).sum())
    d.text((824, yl + k * 20), f'{nm}:  {n * G * G:.0f} mm2  ({100 * n / tot:.0f}% of the {tot * G * G:.0f} mm2 pad zone)', fill=BLACK, font=F13)
okp = pad & (np.abs(dg) <= 0.5)
lines = [
    f'Flat pad face {pad.sum() * G * G:.0f} mm2; {okp.sum() * G * G:.0f} mm2 of it ({100 * okp.sum() / pad.sum():.0f}%) faces surface within +-0.5 mm.',
    f'Console back is only flat between X -32.5 and +32; the outer ~6.5 mm of the pad on each',
    f'side hangs over the falling shoulder (gap 3.5 mm at |X| 33, 6 mm at 36, >9 mm at 37.5).',
    f'Screw pockets at Y 56.5-61.5, |X| 30.5-36.5 are under the pad corners (5-9 mm deep).',
    f'No interference anywhere: minimum gap {gmin:.2f} mm, on the hump crest (Y {YS[jm]:.0f}).',
    f'Door surface is estimated; if the door stands 0.3-0.5 mm proud the minimum is ~1.7-1.9 mm.',
]
for k, t in enumerate(lines):
    d.text((800, yl + 116 + k * 19), t, fill=BLACK, font=F13)
d.text((30, 10), 'Fit check: current backpack on the scanned Game Boy Color back, looking at the back, top edge up.', fill=BLACK, font=F16)
d.text((30, 32), 'Thick black line = backpack outline. Grey = console not covered by the backpack. Magenta bars = openings in the console side walls.', fill=(60, 60, 60), font=F13)
img.save(os.path.join(HERE, 'fitcheck-gap-map.png'))

# ====================================================================================================
# 3. silhouettes and sections
# ====================================================================================================
wb = np.load(S + '/back_design_pts.npy')
wf = np.load(S + '/front_design_pts.npy')
FRONT_T = PORTS['front_t']
h_meas = np.load(S + '/measured.npz')['h']        # as scanned: open battery bay, no door
def load_design(name, kind):
    m = trimesh.load(os.path.join(HERE, 'stl', name))
    v = np.asarray(m.vertices)
    dd = np.c_[v[:, 0], v[:, 2] + bp.Y0, bp.TOP - v[:, 1]] if kind == 'body' else np.c_[-v[:, 0], v[:, 1] + bp.Y0, bp.TOP - v[:, 2]]
    return trimesh.Trimesh(dd, m.faces, process=False)
body, lid = load_design('backpack-body.stl', 'body'), load_design('backpack-lid.stl', 'lid')
ZOFF = H_FLAT + VEL                       # backpack z -> height above the seam plane

CON, CONF, PACK, VELC, BATT = (150, 150, 158), (190, 190, 197), (235, 150, 50), (60, 150, 70), (40, 110, 200)
W, Hh = 1700, 1080
img = Image.new('RGB', (W, Hh), WHITE)
d = ImageDraw.Draw(img)
HLO, HHI = -10.0, 54.0

class View:
    def __init__(self, ox, oy, u0, u1, title, ulabel, sc):
        global d
        self.ox, self.oy, self.u0, self.u1, self.sc = ox, oy, u0, u1, sc
        self.w, self.hh = (u1 - u0) * sc, (HHI - HLO) * sc
        d.text((ox, oy - 22), title, fill=BLACK, font=F13)
        for hh in range(-10, 55, 10):
            x, y = self.px(u0, hh)
            d.line([ox - 5, y, ox, y], fill=BLACK)
            d.text((ox - 28, y - 6), f'{hh:g}', fill=BLACK, font=F11)
            d.line([ox, y, ox + self.w, y], fill=(232, 232, 232))
        for u in np.arange(np.ceil(u0 / 10) * 10, u1 + 0.01, 10):
            x, y = self.px(u, HLO)
            d.line([x, y, x, y + 5], fill=BLACK)
            t = f'{u:g}'
            d.text((x - d.textlength(t, font=F11) / 2, y + 7), t, fill=BLACK, font=F11)
        d.rectangle([ox, oy, ox + self.w, oy + self.hh], outline=BLACK)
        d.text((ox + self.w / 2 - 90, oy + self.hh + 22), ulabel, fill=(90, 90, 90), font=F11)
        x, y = self.px(u0, 0)
        d.line([ox, y, ox + self.w, y], fill=(120, 120, 120))
    def px(self, u, hh):
        return self.ox + (u - self.u0) * self.sc, self.oy + (HHI - hh) * self.sc
    def band(self, us, lo, hi, color, alpha=255):
        """Fill between lo(u) and hi(u), skipping nan. alpha < 255 blends over what is already drawn."""
        global img, d
        us, lo, hi = np.asarray(us, float), np.asarray(lo, float), np.asarray(hi, float)
        ok = np.isfinite(lo) & np.isfinite(hi)
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        k = 0
        while k < len(us):
            if not ok[k]:
                k += 1; continue
            e = k
            while e + 1 < len(us) and ok[e + 1]:
                e += 1
            if e > k:
                pts = [self.px(us[i], hi[i]) for i in range(k, e + 1)] + [self.px(us[i], lo[i]) for i in range(e, k - 1, -1)]
                dl.polygon(pts, fill=color + (alpha,))
            k = e + 1
        img = Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB')
        d = ImageDraw.Draw(img)
    def line(self, pts, color, width=2):
        d.line([self.px(*q) for q in pts], fill=color, width=width)
    def segs(self, sg, color, width=2):
        for a, b in sg:
            d.line([self.px(*a), self.px(*b)], fill=color, width=width)
    def dim(self, u, h0, h1, txt, side=1):
        x0, y0 = self.px(u, h0); x1, y1 = self.px(u, h1)
        d.line([x0, y0, x1, y1], fill=BLACK, width=1)
        for yy in (y0, y1):
            d.line([x0 - 4, yy, x0 + 4, yy], fill=BLACK)
        tw = d.textlength(txt, font=F11)
        tx = x0 + 6 if side > 0 else x0 - 6 - tw
        d.rectangle([tx - 1, (y0 + y1) / 2 - 7, tx + tw + 1, (y0 + y1) / 2 + 6], fill=WHITE)
        d.text((tx, (y0 + y1) / 2 - 7), txt, fill=BLACK, font=F11)
    def text(self, u, hh, txt, color=BLACK, bg=WHITE):
        x, y = self.px(u, hh)
        tw = d.textlength(txt, font=F11)
        if bg:
            d.rectangle([x - 1, y - 1, x + tw + 1, y + 12], fill=bg)
        d.text((x, y), txt, fill=color, font=F11)

def binned(pts, axis, lo, hi, fn, step=0.5):
    us = np.arange(lo + step / 2, hi, step)
    k = np.floor((pts[:, axis] - lo) / step).astype(int)
    okk = (k >= 0) & (k < len(us))
    o = np.full(len(us), -np.inf if fn is np.maximum else np.inf)
    fn.at(o, k[okk], pts[okk, 2])
    o[~np.isfinite(o)] = np.nan
    return us, o

jpk = int(np.nanargmax(np.where((YS > 62) & (YS < 120), P, -1)))
# (a) side silhouette: everything projected along X
sa = 6.5
va = View(60, 80, -2.0, 136.0, '(a) Side silhouette (everything projected across the width). Top edge of the console is at the left.', 'Y = mm down from the top edge', sa)
back_hi = np.nanmax(h, axis=1)
us, front_lo = binned(wf, 1, 0, 134, np.minimum)
va.band(us, front_lo, np.zeros_like(us), CONF)
va.band(YS, np.zeros_like(YS), back_hi, CON)
pk_lo, pk_hi = np.nanmin(U, axis=1) + ZOFF, np.nanmax(T, axis=1) + ZOFF
va.band(YS, pk_lo, pk_hi, PACK)
padrows = (YS > bp.Y0) & (YS < bp.PAD_Y1)
va.band(YS[padrows], np.full(padrows.sum(), H_FLAT), np.full(padrows.sum(), H_FLAT + VEL), VELC)
for Yd in (73.0, 113.0):                   # extent of the estimated door along the crest line
    va.line([(Yd, P[int(Yd / G)]), (Yd, P[int(Yd / G)] - 2.5)], WHITE, 2)
bz0, bz1 = bp.AX_Z - bp.BATTERY_D / 2 + ZOFF, bp.AX_Z + bp.BATTERY_D / 2 + ZOFF
for a, b in (((bp.TUBE_Y1, bz0), (bp.BAT_TOP_Y, bz0)), ((bp.BAT_TOP_Y, bz0), (bp.BAT_TOP_Y, bz1)), ((bp.BAT_TOP_Y, bz1), (bp.TUBE_Y1, bz1))):
    va.line([a, b], BATT, 2)
va.text(bp.TUBE_Y1 - 30, bz1 - 6, 'blue: bare end of the battery', BATT, None)
va.text(bp.TUBE_Y1 - 30, bz1 - 8.2, '(stand-in, not in the STL)', BATT, None)
va.dim(2.5, -FRONT_T, H_FLAT + VEL + bp.TOP, f'{FRONT_T + H_FLAT + VEL + bp.TOP:.1f} overall', 1)
va.dim(21, -FRONT_T, H_FLAT, f'{FRONT_T + H_FLAT:.1f} console at the flat', -1)
va.dim(131.5, -FRONT_T, P[jpk], f'{FRONT_T + P[jpk]:.1f} console at the hump', -1)
va.dim(YS[jpk], P[jpk], bp.Z_REL + ZOFF, f'{bp.Z_REL + ZOFF - P[jpk]:.1f} gap', 1)
va.dim(64.0, float(back_hi[int(64.0 / G)]), bp.Z_REL + ZOFF, f'{bp.Z_REL + ZOFF - float(back_hi[int(64.0 / G)]):.1f}', 1)
va.text(31, H_FLAT - 3.5, f'flat back {H_FLAT:.1f} above the seam', WHITE, None)
va.text(70, 14.5, f'hump crest {P[jpk]:.1f}; between the white ticks the', WHITE, None)
va.text(70, 12.3, f'surface is the ESTIMATED battery door', WHITE, None)
va.text(34, 3.5, 'back shell (scan)', WHITE, None); va.text(34, -3.0, 'front shell (scan)', BLACK, None)
va.text(34, H_FLAT + VEL + 14, 'backpack (STL, as designed)', BLACK, None)
va.text(31, H_FLAT + VEL - 0.4, f'{VEL:g} mm velcro, pad Y {bp.Y0}-{bp.PAD_Y1:g}', WHITE, None)
va.text(1, 9.5, 'cartridge well', BLACK)
d.text((60 - 34, 80 - 22), 'mm', fill=BLACK, font=F11)

# key numbers next to (a)
tx, ty = 60 + int(138 * sa) + 40, 80
bat_c = (bp.BAT_STOP_Y + bp.BAT_TOP_Y) / 2
notes = [
    'Key numbers (mm)',
    f'Console thickness: {FRONT_T + H_FLAT:.1f} at the flat, {FRONT_T + P[jpk]:.1f} at the hump crest.',
    f'Backpack: {bp.TOP:.1f} tall + {VEL:g} velcro = {bp.TOP + VEL:.1f} off the flat back.',
    f'Console + backpack: {FRONT_T + H_FLAT + VEL + bp.TOP:.1f} overall.',
    f'Backpack covers Y {bp.Y0}-{bp.YEND} of {133.5}; only Y {bp.Y0}-{bp.PAD_Y1:g}',
    f'is velcro pad, the other {bp.YEND - bp.PAD_Y1:.1f} mm hangs over the hump.',
    f'Smallest gap {float(np.nanmin(gap)):.2f} at the hump crest, Y {YS[jpk]:.0f}.',
    f'Design assumed a 5.0 hump; the scan says {P[jpk] - H_FLAT:.2f}.',
    f'Battery (Y {bp.BAT_STOP_Y:.0f}-{bp.BAT_TOP_Y:.0f}) is centred at Y {bat_c:.0f},',
    f'{bat_c - bp.PAD_Y1:.0f} mm beyond the end of the velcro pad.',
    'Grey shapes are the scan; the battery door',
    'is not in the scan (estimated, see heightmap note).',
]
for k, t in enumerate(notes):
    d.text((tx, ty + k * 21), t, fill=BLACK, font=F16 if k == 0 else F13)

# lower row: (b) end silhouette, (c) section at Y 45, (d) section at Y 90
sb_ = 5.8
oy2 = 80 + int((HHI - HLO) * sa) + 110
xo = [60, 60 + 545, 60 + 1090]
def front_profile(Yc=None, half=0.75):
    sf = wf if Yc is None else wf[np.abs(wf[:, 1] - Yc) < half]
    us, lo = binned(sf, 0, -40, 40, np.minimum, 1.0)
    return np.interp(XS, us[np.isfinite(lo)], lo[np.isfinite(lo)], left=np.nan, right=np.nan)
def pack_section(Yc):
    out_ = []
    for m in (body, lid):
        sg = trimesh.intersections.mesh_plane(m, (0, 1, 0), (0, Yc, 0))
        out_ += [((a[0], a[2] + ZOFF), (b[0], b[2] + ZOFF)) for a, b in sg]
    return out_

vb = View(xo[0], oy2, -42.0, 42.0, '(b) End silhouette from the bottom end (all Y overlaid)', 'X mm (+ = link-port side)', sb_)
fl = front_profile()
allhi = np.nanmax(h, axis=0)
vb.band(XS, fl, np.zeros_like(XS), CONF)
vb.band(XS, np.zeros_like(XS), allhi, CON)
vb.band(XS, np.nanmin(U, axis=0) + ZOFF, np.nanmax(T, axis=0) + ZOFF, PACK, 150)
r45 = h[int(45 / G)]
vb.line([(XS[i], r45[i]) for i in range(NX) if np.isfinite(r45[i])], WHITE, 2)
vb.text(-24, 8, 'white line: back surface at Y 45 (flat zone)', WHITE, None)
vb.text(-30, 4.5, f'the hump (to {P[jpk]:.1f}) shows through the pad level', WHITE, None)
vb.text(-36, 46, f'pad underside is at {ZOFF:.1f}; the hump is at other Y,', BLACK, None)
vb.text(-36, 43.6, 'under the relieved part - no contact, see (a)', BLACK, None)
vb.dim(-41, -FRONT_T, H_FLAT + VEL + bp.TOP, f'{FRONT_T + H_FLAT + VEL + bp.TOP:.1f}', 1)

def section_view(k, Yc, title, est=False):
    v = View(xo[k], oy2, -42.0, 42.0, title, 'X mm (+ = link-port side)', sb_)
    j = int(Yc / G)
    fl = front_profile(Yc)
    top = h_meas[j] if est else h[j]
    v.band(XS, fl, np.zeros_like(XS), CONF)
    v.band(XS, np.zeros_like(XS), np.where(np.isfinite(top), np.maximum(top, 0), np.nan), CON)
    if est:
        dm = np.where(door[j])[0]
        v.line([(XS[i], h[j, i]) for i in dm], (200, 30, 30), 3)
    v.segs(pack_section(Yc), (190, 100, 0), 2)
    return v
vc = section_view(1, 45.0, '(c) Cross-section at Y 45 (through the velcro pad)')
padx = XS[pad[int(45 / G)]]
vc.band(padx, np.full(len(padx), H_FLAT), np.full(len(padx), H_FLAT + VEL), VELC)
vc.text(-14, H_FLAT + VEL - 0.5, f'{VEL:g} mm velcro (flat pad face)', WHITE, None)
for Xd, sd in ((36.0, -1), (-36.0, 1)):
    i = int((Xd - X0) / G)
    vc.dim(Xd, float(h[int(45 / G), i]), ZOFF, f'{gap[int(45 / G), i]:.1f}', sd)
q = PORTS['ports']['volume wheel']
vc.line([(39.9, q['bottom']), (39.9, q['top'])], (200, 0, 160), 4)
vc.text(10, -7.6, 'magenta: volume wheel slot', (200, 0, 160), None)
vc.text(-33, 46, 'battery', BLACK, None); vc.text(6, 40, 'ESP32 bay', BLACK, None)
vc.text(-20, 6, 'console (outer surface from the scan)', WHITE, None)
vd = section_view(2, 90.0, '(d) Cross-section at Y 90 (hump crest)', est=True)
vd.dim(0.0, float(h[int(90 / G), 80]), bp.Z_REL + ZOFF, f'{gap[int(90 / G), 80]:.1f} gap', 1)
vd.text(-23, 15.4, 'red: battery door surface, ESTIMATED', (200, 30, 30), None)
vd.text(-22, 9, 'open battery bay as scanned (no door)', BLACK, None)
vd.dim(-34.5, float(h[int(90 / G), int((-34.5 - X0) / G)]), float(U[int(90 / G), int((-34.5 - X0) / G)]) + ZOFF,
       f'{gap[int(90 / G), int((-34.5 - X0) / G)]:.1f}', -1)
d.text((30, 10), 'Console + current backpack. Heights in mm above the shell seam plane, back of the console up.', fill=BLACK, font=F16)
d.text((30, 34), 'Grey = console from the scan (solid fill, the shells are really hollow), orange = backpack, green = velcro.', fill=(60, 60, 60), font=F13)
img.save(os.path.join(HERE, 'fitcheck-silhouettes.png'))
print('wrote 3 images')
