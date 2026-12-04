"""Fit check: current backpack (enclosure/stl) against the laser scan of the Game Boy Color back shell.

Run (from the project root), in this order:
  .venv/bin/python -I enclosure/fitcheck_cache.py reference <scratch>     # parse the OBJs once
  .venv/bin/python -I enclosure/fitcheck_surface.py <scratch>             # level + resample the back shell
  .venv/bin/python -I enclosure/fitcheck.py <scratch>                     # this file: numbers + images

Writes enclosure/gbc-back-heightmap.npy (+ -source.npy, .json) and enclosure/fitcheck-*.png.
Frame = backpack.py's design frame: X across (0 = console centre, +X = link-port side, which is on the
RIGHT when you look at the back), Y = mm down from the console's top edge. Heights h are mm proud of the
shell seam plane. All pictures are drawn looking at the back of the console, top edge up.
"""
import sys, os, json
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fitcheck_raster import raster
from fitcheck_surface import G, X0, Y0G, NX, NY, grid_xy
import backpack as bp                      # constants only; nothing is rebuilt or written

S = sys.argv[1]
XS, YS = grid_xy()
VEL = bp.VELCRO
np.seterr(all='ignore')

def ci(X): return int(np.floor((X - X0) / G))
def rj(Y): return int(np.floor((Y - Y0G) / G))

def out(*a):
    print(*a)

# ====================================================================================================
# 1. measured surface, flat level, battery-door estimate
# ====================================================================================================
M = np.load(S + '/measured.npz')
h_meas = M['h'].copy()

# flat level: median over the pad zone away from the side shoulders and the label recesses
zone = h_meas[rj(28.5):rj(44.0), ci(-28):ci(28)]
H_FLAT = float(np.nanmedian(zone))

# longitudinal profile of the swell, read on the crests either side of the battery opening (measured)
strip = np.r_[np.arange(ci(-31.2), ci(-30.2) + 1), np.arange(ci(30.2), ci(31.2) + 1)]
P = np.nanmedian(h_meas[:, strip], axis=1)

# battery door footprint = where the measured surface drops >0.6 mm below that profile inside the opening
door = np.zeros_like(h_meas, bool)
for j in range(NY):
    if 72.5 < YS[j] < 113.0:
        door[j] = (~(h_meas[j] > P[j] - 0.6)) & (np.abs(XS) < 31)
h = h_meas.copy()
h[door] = np.broadcast_to(P[:, None], h.shape)[door]
source = np.zeros(h.shape, np.uint8)       # 0 = no surface, 1 = measured, 2 = estimated (battery door)
source[np.isfinite(h_meas)] = 1
source[door] = 2
np.save(os.path.join(HERE, 'gbc-back-heightmap.npy'), h.astype(np.float32))
np.save(os.path.join(HERE, 'gbc-back-heightmap-source.npy'), source)

# ====================================================================================================
# 2. description of the back
# ====================================================================================================
def largest_rect(mask):
    """Largest all-true axis-aligned rectangle; returns (area_cells, j0, j1, i0, i1) inclusive."""
    best = (0, 0, 0, 0, 0)
    hgt = np.zeros(mask.shape[1], int)
    for j in range(mask.shape[0]):
        hgt = np.where(mask[j], hgt + 1, 0)
        stack = []
        for i in range(len(hgt) + 1):
            cur = hgt[i] if i < len(hgt) else 0
            start = i
            while stack and stack[-1][1] >= cur:
                s, hh = stack.pop()
                if hh * (i - s) > best[0]:
                    best = (hh * (i - s), j - hh + 1, j, s, i - 1)
                start = s
            stack.append((start, cur))
    return best

def connected(mask, seed):
    reg = np.zeros_like(mask); reg[seed] = mask[seed]
    while True:
        g = reg.copy()
        g[1:] |= reg[:-1]; g[:-1] |= reg[1:]; g[:, 1:] |= reg[:, :-1]; g[:, :-1] |= reg[:, 1:]
        g &= mask
        if g.sum() == reg.sum():
            return reg
        reg = g

out('=' * 100)
out(f'FLAT LEVEL: {H_FLAT:.2f} mm proud of the seam plane (median, Y 28.5-44, |X| < 28)')
dev = h_meas - H_FLAT
seed = (rj(40.0), ci(0.0))
flat_stats = {}
region = (np.abs(XS)[None, :] < 37) & (YS[:, None] < 75)
for tol in (0.15, 0.3, 0.4, 0.5):
    reg = connected((np.abs(dev) <= tol) & region, seed)
    jj, ii = np.where(reg)
    a, j0, j1, i0, i1 = largest_rect(reg)
    flat_stats[tol] = dict(area=reg.sum() * G * G, x=(XS[ii.min()] - G / 2, XS[ii.max()] + G / 2),
                           y=(YS[jj.min()] - G / 2, YS[jj.max()] + G / 2),
                           rect=(XS[i0] - G / 2, XS[i1] + G / 2, YS[j0] - G / 2, YS[j1] + G / 2))
    r = flat_stats[tol]
    out(f'  flat within +-{tol} mm (connected patch): {r["area"]:.0f} mm2, X {r["x"][0]:.1f}..{r["x"][1]:.1f}, '
        f'Y {r["y"][0]:.1f}..{r["y"][1]:.1f}; largest rectangle X {r["rect"][0]:.1f}..{r["rect"][1]:.1f} '
        f'({r["rect"][1] - r["rect"][0]:.1f} wide) x Y {r["rect"][2]:.1f}..{r["rect"][3]:.1f} ({r["rect"][3] - r["rect"][2]:.1f} long)')
core = h_meas[rj(28.0):rj(58.0), ci(-30):ci(30)]
out(f'  inside X -30..30, Y 28..58: min {np.nanmin(core):.2f}, max {np.nanmax(core):.2f}, sd {np.nanstd(core):.3f}')
pl_y, pl_x = np.meshgrid(YS[rj(28.5):rj(44.0)], XS[ci(-28):ci(28)], indexing='ij')
okz = np.isfinite(zone) & (np.abs(zone - H_FLAT) < 0.12)
cf = np.linalg.lstsq(np.c_[pl_x[okz], pl_y[okz], np.ones(okz.sum())], zone[okz], rcond=None)[0]
out(f'  plane through the flat (label recess excluded): slope {cf[0] * 1000:.2f} um/mm across, {cf[1] * 1000:.2f} um/mm along '
    f'(= {cf[0] * 56:.2f} mm over 56 mm width, {cf[1] * 30:.2f} mm over 30 mm length) relative to the seam plane')

out('LONG PROFILE on the centreline strip |X|<5 (median) and on the crests |X|=30.2-31.2:  Y: centre / crest  (h - flat)')
line = []
for Y in np.arange(20.25, 133, 2.0):
    j = rj(Y)
    line.append(f'{Y:.0f}: {np.nanmedian(h[j, ci(-5):ci(5)]) - H_FLAT:+.2f}/{P[j] - H_FLAT:+.2f}')
for k in range(0, len(line), 8):
    out('   ' + '   '.join(line[k:k + 8]))

def cross(Ya, Yb, label):
    prof = np.nanmedian(h[rj(Ya):rj(Yb)], axis=0)
    ref = np.nanmedian(prof[ci(-20):ci(20)]) if label != 'hump' else np.nanmax(prof[ci(-32):ci(32)])
    out(f'CROSS PROFILE {label}, Y {Ya}-{Yb} (median over the band); reference level {ref:.2f}:')
    edge = {}
    for sg, name in ((1, '+X link side'), (-1, '-X power side')):
        cols = [i for i in range(NX) if sg * XS[i] > 20 and np.isfinite(prof[i])]
        xo = bp.GBC_W / 2
        drops = {}
        for d in (0.3, 0.5, 1.0, 2.0, 3.0, 4.0):
            inner = [sg * XS[i] for i in sorted(cols, key=lambda i: sg * XS[i]) if ref - prof[i] >= d]
            drops[d] = min(inner) - G / 2 if inner else None
        edge[name] = (xo, drops)
        out(f'   {name}: nominal edge |X| = {xo:.2f}; surface is down by ' +
            ', '.join(f'{d} mm at |X|={x:.1f} ({xo - x:.1f} in from the edge)' for d, x in drops.items() if x))
    out('   h - ref at |X| = 28,30,31,32,33,34,35,36,37,38:  +X: ' +
        ' '.join(f'{prof[ci(x)] - ref:+.2f}' for x in (28, 30, 31, 32, 33, 34, 35, 36, 37, 38)) + '   -X: ' +
        ' '.join(f'{prof[ci(-x - 0.01)] - ref:+.2f}' for x in (28, 30, 31, 32, 33, 34, 35, 36, 37, 38)))
    return edge
edge_flat = cross(29.0, 44.0, 'flat zone')
edge_hump = cross(86.0, 94.0, 'hump')

jpk = int(np.nanargmax(np.where((YS > 62) & (YS < 120), P, -1)))
out(f'HUMP: crest {P[jpk]:.2f} mm off the seam = {P[jpk] - H_FLAT:.2f} mm proud of the flat, at Y {YS[jpk]:.1f} '
    f'({133.48 - YS[jpk]:.1f} from the bottom edge)')
for d in (0.3, 0.5, 1.0, 2.0, 3.0, 4.0):
    cen = np.nanmedian(h[:, ci(-25):ci(25)], axis=1)
    up = [YS[j] for j in range(rj(50), jpk) if cen[j] - H_FLAT >= d]
    dn = [YS[j] for j in range(jpk, rj(126)) if P[j] - H_FLAT >= d]
    out(f'   {d} mm proud of the flat from Y {min(up) - G / 2:.1f} to Y {max(dn) + G / 2:.1f}')
jd, idr = np.where(door)
out(f'BATTERY DOOR (estimated cells): X {XS[idr.min()] - G / 2:.1f}..{XS[idr.max()] + G / 2:.1f}, Y {YS[jd.min()] - G / 2:.1f}..{YS[jd.max()] + G / 2:.1f}, '
    f'{door.sum() * G * G:.0f} mm2; lower edge at |X|=28: Y {YS[np.where(door[:, ci(28)])[0].max()] + G / 2:.1f}, at centre: Y {YS[np.where(door[:, ci(0)])[0].max()] + G / 2:.1f}')
above = h_meas[rj(71.0):rj(72.5), ci(-29):ci(29)] - P[rj(71.0):rj(72.5), None]
below = h_meas[rj(113.5):rj(116.0)][:, np.r_[ci(-29):ci(-8), ci(8):ci(29)]] - P[rj(113.5):rj(116.0), None]
out(f'   flat-across check just above the door (Y 71-72.5, |X|<29) vs crest profile: mean {np.nanmean(above):+.2f}, min {np.nanmin(above):+.2f}, max {np.nanmax(above):+.2f}')
out(f'   flat-across check just below the door (Y 113.5-116, 8<|X|<29): mean {np.nanmean(below):+.2f}, min {np.nanmin(below):+.2f}, max {np.nanmax(below):+.2f}')
ledge = h_meas[rj(74.0):rj(75.0), ci(-27):ci(27)]
out(f'   door seat ledge along the top edge: {np.nanmedian(ledge):.2f} ({np.nanmedian(P[rj(74.0):rj(75.0)]) - np.nanmedian(ledge):.2f} below the surface); '
    f'ledge at X -29.75 / +29.75, Y 84-98: {np.nanmedian(h_meas[rj(84):rj(98), ci(-29.75)]):.2f} / {np.nanmedian(h_meas[rj(84):rj(98), ci(29.75)]):.2f} (crest {P[jpk]:.2f}); bottom lip Y 106-110: {np.nanmedian(h_meas[rj(106):rj(110), ci(-25):ci(25)]):.2f}')

# carrying box: floor profile along its length (it is a pure extrusion: identical at every x)
box = np.load(S + '/case_obj_1_top.npy')
gb = 0.25
bcol = box[:, int(50.9 / gb)]
yb = (np.arange(len(bcol)) + 0.5) * gb
bflat = float(np.nanmedian(bcol[int(90 / gb):int(130 / gb)]))
bh = bflat - bcol
across = np.nanmax(np.abs(box[int(20 / gb):int(105 / gb), int(25 / gb):int(77 / gb)] - bcol[int(20 / gb):int(105 / gb), None]))
best = None
for off in np.arange(128, 140, 0.25):
    Ys = off - yb
    ok = (Ys > 64) & (Ys < 120) & np.isfinite(bh)
    e = np.interp(Ys[ok], YS, P) - H_FLAT - bh[ok]
    if best is None or e.std() < best[0]:
        best = (e.std(), off, e.mean(), e.min(), e.max())
kpk = int(np.nanargmax(np.where((yb > 20) & (yb < 80), bh, -9)))
out(f'CARRYING BOX floor: flat {bflat:.2f}, varies by at most {across:.2f} mm across its width (pure extrusion); hump peak {bh[kpk]:.2f} proud of its flat, '
    f'{yb[kpk] - yb[np.where(bcol < 20)[0][0]]:.1f} mm from its bottom inner wall')
out(f'   aligned to the scan (box y -> Y = {best[1]:.2f} - y): scan crest profile minus box profile over Y 64-120: mean {best[2]:+.2f}, '
    f'range {best[3]:+.2f}..{best[4]:+.2f}, sd {best[0]:.2f}  => box hump is {-best[2]:.2f} mm taller than the scanned rails')

# features
out('FEATURES (measured):')
well = h_meas[rj(2):rj(20), ci(-26):ci(26)]
sh = np.r_[h_meas[rj(2):rj(14), ci(30.5):ci(36.5)].ravel(), h_meas[rj(2):rj(14), ci(-36.5):ci(-30.5)].ravel()]
out(f'   cartridge well floor: h {np.nanmedian(well):.2f} ({H_FLAT - np.nanmedian(well):.2f} below the flat); shoulders either side: h {np.nanmedian(sh):.2f} ({H_FLAT - np.nanmedian(sh):.2f} below the flat)')
row = h_meas[rj(10.0)]
wi = [XS[i] for i in range(ci(-36), ci(36)) if row[i] < np.nanmedian(sh) - 0.5]
out(f'   well floor spans X {min(wi) - G / 2:.1f}..{max(wi) + G / 2:.1f} at Y 10')
colc = h_meas[:, ci(0.0)]
slot = [YS[j] for j in range(rj(15), rj(35)) if not np.isfinite(colc[j])]
out(f'   cartridge slot opening (no surface) on the centreline: Y {min(slot) - G / 2:.1f}..{max(slot) + G / 2:.1f}')
rows = [XS[i] for i in range(NX) if not np.isfinite(h_meas[rj(25.0), i]) and abs(XS[i]) < 36]
out(f'   slot opening spans X {min(rows) - G / 2:.1f}..{max(rows) + G / 2:.1f} at Y 25')
for X in (0.0, 20.0, -20.0, 33.0, -33.0):
    c = h_meas[:, ci(X)]
    ys_ = [YS[j] for j in range(rj(20), rj(40)) if c[j] > H_FLAT - 0.5]
    out(f'   at X {X:+.0f} the surface first comes within 0.5 of the flat level at Y {min(ys_) - G / 2:.1f}' if ys_ else f'   at X {X:+.0f}: never within 0.5 of flat')

def blobs(mask, name, minc=3):
    left = mask.copy()
    res = []
    while left.any():
        s = tuple(np.argwhere(left)[0])
        reg = connected(left, s)
        left &= ~reg
        if reg.sum() >= minc:
            jj, ii = np.where(reg)
            res.append((reg.sum() * G * G, XS[ii.min()] - G / 2, XS[ii.max()] + G / 2, YS[jj.min()] - G / 2, YS[jj.max()] + G / 2,
                        float(np.nanmin(np.where(reg, h_meas, np.nan))) if np.isfinite(np.where(reg, h_meas, np.nan)).any() else float('nan')))
    for r in res:
        out(f'   {name}: X {r[1]:.1f}..{r[2]:.1f}, Y {r[3]:.1f}..{r[4]:.1f} ({r[2] - r[1]:.1f} x {r[4] - r[3]:.1f}), {r[0]:.0f} mm2, lowest h {r[5]:.2f}')
    return res
# pits in the flat/shoulder surface outside the well, slot and door
inside = np.zeros_like(door)
for j in range(NY):
    ok = np.where(np.isfinite(h_meas[j]))[0]
    if len(ok):
        inside[j, ok[0] + 5:ok[-1] - 4] = True                     # ignore the outer 2.5 mm (side walls)
ref = np.where(YS[:, None] < 21.5, np.where(np.abs(XS)[None, :] > 29.8, np.nanmedian(sh), np.nanmedian(well)), np.nan)
pit_top = inside & (YS[:, None] < 21.0) & ~(h_meas > ref - 1.0)
blobs(pit_top, 'hole/pit in the cartridge-well area', 6)
env = np.broadcast_to(np.maximum(P, H_FLAT)[:, None], h.shape)
side_band = inside & (YS[:, None] > 50) & (YS[:, None] < 70) & (np.abs(XS)[None, :] > 29.5) & (np.abs(XS)[None, :] < 36.5)
exp_ = np.nanmedian(h_meas[rj(50):rj(54)], axis=0)[None, :] + (np.maximum(P, H_FLAT)[:, None] - H_FLAT)
pit_side = side_band & ~(h_meas > exp_ - 1.5)
blobs(pit_side, 'side pocket (screw recess)', 6)
lab = np.isfinite(dev) & (dev < -0.10) & (dev > -0.40) & (YS[:, None] > 28) & (YS[:, None] < 57) & (np.abs(XS)[None, :] < 31)
res = blobs(lab, 'label recess (0.1-0.4 below flat, part within Y<57)', 40)
for (xa, xb, ya, yb_) in ((-9, 9, 34.2, 36.8), (-27, 27, 47, 56)):
    out(f'      depth in X {xa}..{xb}, Y {ya}..{yb_}: {H_FLAT - np.nanmedian(h_meas[rj(ya):rj(yb_), ci(xa):ci(xb)]):.2f} mm (median)')
c0 = h_meas[:, ci(-20.0)] - np.maximum(P, H_FLAT)
out('   large label recess, depth below the crest-line profile at X=-20 by Y: ' +
    ' '.join(f'{Y}:{-(h_meas[rj(Y), ci(-20.0)] - (H_FLAT if Y < 60 else P[rj(Y)])):.2f}' for Y in (44, 45, 46, 50, 56, 62, 66, 70, 71, 72, 73)))
latch = h_meas[rj(113.0):rj(120.0), ci(-8):ci(8)] - P[rj(113.0):rj(120.0), None]
jj, ii = np.where(latch < -0.3)
out(f'   latch finger scoop below the door: X {XS[ci(-8) + ii.min()] - G / 2:.1f}..{XS[ci(-8) + ii.max()] + G / 2:.1f}, Y 113..{YS[rj(113.0) + jj.max()] + G / 2:.1f}, up to {-np.nanmin(latch):.2f} mm deep')
bot = np.nanmedian(h[:, ci(-20):ci(20)], axis=1)
out('   bottom roll-off (centre band): ' + ', '.join(f'Y {Y}: {bot[rj(Y)] - H_FLAT:+.1f}' for Y in (112, 116, 120, 124, 126, 128, 130, 132)))

# ====================================================================================================
# 3. backpack placed as designed
# ====================================================================================================
def load_design(name, kind):
    m = trimesh.load(os.path.join(HERE, 'stl', name))
    v = np.asarray(m.vertices)
    if kind == 'body':      # inverse of backpack.to_bed_body
        d = np.c_[v[:, 0], v[:, 2] + bp.Y0, bp.TOP - v[:, 1]]
    else:                   # inverse of backpack.to_bed_lid
        d = np.c_[-v[:, 0], v[:, 1] + bp.Y0, bp.TOP - v[:, 2]]
    return trimesh.Trimesh(d, m.faces, process=False)
body, lid = load_design('backpack-body.stl', 'body'), load_design('backpack-lid.stl', 'lid')
allv = np.vstack([body.vertices, lid.vertices])
out('=' * 100)
out(f'BACKPACK (from the STLs, back in the design frame): X {allv[:, 0].min():.2f}..{allv[:, 0].max():.2f}, Y {allv[:, 1].min():.2f}..{allv[:, 1].max():.2f}, '
    f'z {allv[:, 2].min():.2f}..{allv[:, 2].max():.2f} (z=0 is the velcro face; flat back at z=-{VEL})')
tri = np.vstack([body.triangles, lid.triangles])
uq = raster(tri, 0, 1, 2, X0, Y0G, G / 2, NX * 2, NY * 2, 'min')
tq = raster(tri, 0, 1, 2, X0, Y0G, G / 2, NX * 2, NY * 2, 'max')
U = np.nanmin(uq.reshape(NY, 2, NX, 2), axis=(1, 3))               # underside, z
T = np.nanmax(tq.reshape(NY, 2, NX, 2), axis=(1, 3))
zc = h - H_FLAT - VEL                                              # console surface in backpack z
gap = U - zc
foot = np.isfinite(U)
both = foot & np.isfinite(zc)
out(f'footprint {foot.sum() * G * G:.0f} mm2; over console surface {both.sum() * G * G:.0f} mm2; footprint cells with no console surface below: {(foot & ~np.isfinite(zc)).sum() * G * G:.0f} mm2')
nos = foot & ~np.isfinite(zc)
if nos.any():
    jj, ii = np.where(nos)
    out(f'   those cells: X {XS[ii.min()]:.1f}..{XS[ii.max()]:.1f}, Y {YS[jj.min()]:.1f}..{YS[jj.max()]:.1f} (beyond the console outline / over an opening)')
jm, im = np.unravel_index(np.nanargmin(np.where(both, gap, np.nan)), gap.shape)
out(f'MIN GAP overall: {gap[jm, im]:.2f} mm at X {XS[im]:.1f}, Y {YS[jm]:.1f} ({"estimated door" if source[jm, im] == 2 else "measured"})')
for nm, sel in (('measured surface only', both & (source == 1)), ('estimated door only', both & (source == 2))):
    if sel.any():
        j_, i_ = np.unravel_index(np.nanargmin(np.where(sel, gap, np.nan)), gap.shape)
        out(f'   min gap over {nm}: {gap[j_, i_]:.2f} mm at X {XS[i_]:.1f}, Y {YS[j_]:.1f}; cells with gap < 0: {(sel & (gap < 0)).sum()}, < 1 mm: {(sel & (gap < 1)).sum() * G * G:.0f} mm2, < 2 mm: {(sel & (gap < 2)).sum() * G * G:.0f} mm2')
pad = foot & (U < 0.02)
relief = foot & (U > 0.02)
out(f'PAD (underside at z=0): {pad.sum() * G * G:.0f} mm2, X {XS[np.where(pad)[1].min()] - G / 2:.1f}..{XS[np.where(pad)[1].max()] + G / 2:.1f}, Y {YS[np.where(pad)[0].min()] - G / 2:.1f}..{YS[np.where(pad)[0].max()] + G / 2:.1f}')
padfull = foot & (YS[:, None] < bp.PAD_Y1)
out(f'   pad zone incl. rounded edges (README "78.6 x 32.5"): {padfull.sum() * G * G:.0f} mm2')
pg = np.where(pad, gap, np.nan)
out(f'   gap under the pad: min {np.nanmin(pg):.2f}, median {np.nanmedian(pg):.2f}, max {np.nanmax(pg):.2f}; pad cells over an opening/no surface: {(pad & ~np.isfinite(zc)).sum() * G * G:.0f} mm2')
pad_tol = {}
for tol in (0.3, 0.5, 1.0):
    okp = pad & (np.abs(gap - VEL) <= tol)
    pad_tol[tol] = okp.sum() * G * G
    out(f'   pad area facing surface within {VEL} +-{tol} mm: {okp.sum() * G * G:.0f} mm2 = {100 * okp.sum() / pad.sum():.0f}% of the flat pad face, {100 * okp.sum() / padfull.sum():.0f}% of the pad zone')
far = pad & (gap > VEL + 0.5)
out(f'   pad area with gap > {VEL + 0.5}: {far.sum() * G * G:.0f} mm2; of which |X|>32: {(far & (np.abs(XS)[None, :] > 32)).sum() * G * G:.0f} mm2; pad area with gap < {VEL - 0.5}: {(pad & (gap < VEL - 0.5)).sum() * G * G:.0f} mm2')
out('   gap under the pad zone by |X| (median over Y 30-55):  ' + '  '.join(
    f'{x}: {np.nanmedian(gap[rj(30):rj(55), ci(x)]):.1f}/{np.nanmedian(gap[rj(30):rj(55), ci(-x - 0.01)]):.1f}' for x in (0, 20, 30, 32, 33, 34, 35, 36, 37, 38, 39)) + '   (+X/-X)')
out('   gap along the centre strip |X|<25 (min over the strip) by Y:  ' + '  '.join(
    f'{Y}: {np.nanmin(gap[rj(Y), ci(-25):ci(25)]):.2f}' for Y in (28, 34, 40, 46, 52, 56, 58, 59, 59.6, 60.2, 61, 62, 66, 70, 74, 80, 86, 90, 94, 100, 106, 112, 118, 124, 127)))
out('   gap on the crests |X|=30.75 by Y:  ' + '  '.join(
    f'{Y}: {min(gap[rj(Y), ci(30.75)], gap[rj(Y), ci(-30.75)]):.2f}' for Y in (56, 60.2, 62, 66, 70, 74, 80, 86, 90, 94, 100, 106, 112, 118)))
out(f'   underside levels: pad z=0 to Y {bp.PAD_Y1}; relief z={bp.Z_REL} beyond; battery column ends Y {bp.TUBE_Y1:.1f}; bay tail to Y {bp.YEND}')
# what the design assumed vs the scan
out(f'DESIGN ASSUMED: flat Y {bp.FLAT_Y0}-{bp.FLAT_Y1}, full-width step of {bp.HUMP_H} mm from Y {bp.HUMP_Y0} to {bp.HUMP_Y1}, relief margin {bp.HUMP_MARGIN}.')
out(f'   scan: hump is {P[jpk] - H_FLAT:.2f} mm, so the real margin over the crest is {bp.Z_REL + VEL - (P[jpk] - H_FLAT):.2f} mm (with {VEL} mm velcro); with the velcro squashed to 2 mm: {bp.Z_REL + 2 - (P[jpk] - H_FLAT):.2f} mm')
rise60 = np.nanmax(h[rj(bp.PAD_Y1 - 0.5), ci(-32):ci(32)]) - H_FLAT
out(f'   surface at the end of the pad (Y {bp.PAD_Y1 - 0.25:.2f}) is {rise60:+.2f} mm relative to the flat (max over |X|<32)')

# silhouettes / width
out('WIDTH: console outline half-width vs backpack half-width (+X / -X) by Y:')
w = np.load(S + '/back_design_pts.npy')
wf = np.load(S + '/front_design_pts.npy')
for Y in (28, 30, 35, 40, 45, 50, 60, 80, 100, 115, 120, 123, 125, 126, 127, 127.5):
    s = w[(w[:, 1] > Y - 0.4) & (w[:, 1] < Y + 0.4)]
    f_ = wf[(wf[:, 1] > Y - 0.4) & (wf[:, 1] < Y + 0.4)]
    cols = np.where(foot[rj(Y)])[0]
    bx = (XS[cols.max()] + G / 2, -(XS[cols.min()] - G / 2)) if len(cols) else (float('nan'),) * 2
    out(f'   Y {Y:6.1f}: back shell {s[:, 0].max():.2f} / {-s[:, 0].min():.2f}; front shell {f_[:, 0].max():.2f} / {-f_[:, 0].min():.2f}; backpack {bx[0]:.2f} / {bx[1]:.2f}')

# ports in the side walls
def notch(pts, sg, sign_h, thr, band=1.2):
    """Y range where the outer wall's seam edge is cut back by more than thr (sign_h=+1 back shell, -1 front)."""
    ys_, dep = [], []
    for Y in np.arange(0.25, 133, 0.5):
        s = pts[(pts[:, 1] >= Y - 0.25) & (pts[:, 1] < Y + 0.25)]
        if len(s) < 5:
            continue
        xo = (s[:, 0] * sg).max()
        b = s[(s[:, 0] * sg) > xo - band]
        d = (b[:, 2].min() if sign_h > 0 else -b[:, 2].max())
        ys_.append(Y); dep.append(d)
    return np.array(ys_), np.array(dep)
out('SIDE-WALL OPENINGS (heights relative to the seam plane; + = into the back shell, - = into the front shell):')
ports = {}
for name, sg, ya, yb_ in (('link port', 1, 26, 40.5), ('volume wheel', 1, 40.5, 56), ('power switch', -1, 26, 46), ('strap hole', 1, 3, 12)):
    yy, db = notch(w, sg, 1, 0.3)
    yf, df = notch(wf, sg, -1, 0.3)
    sb = (yy > ya) & (yy < yb_) & (db > 0.5)
    sf = (yf > ya) & (yf < yb_)
    top = float(np.median(db[sb]))
    fr = df[sf]
    lowf = -float(np.median(fr[fr > 0.3])) if (fr > 0.3).sum() > 4 else (float(np.median(-fr[fr < -0.3])) if (fr < -0.3).sum() > 4 else 0.0)
    ports[name] = dict(y0=float(yy[sb].min() - 0.25), y1=float(yy[sb].max() + 0.25), top=top, bottom=lowf)
    p = ports[name]
    out(f'   {name} ({"+X" if sg > 0 else "-X"} side): Y {p["y0"]:.1f}..{p["y1"]:.1f} ({p["y1"] - p["y0"]:.1f} long), opening from h {p["bottom"]:+.2f} to {p["top"]:+.2f} '
        f'({p["top"] - p["bottom"]:.1f} tall); its top edge is {H_FLAT - p["top"]:.1f} mm below the flat back and {H_FLAT + VEL - p["top"]:.1f} mm below the backpack underside (z=0)')
out(f'   backpack: top end at Y {bp.Y0}; link-cable hole in the +X wall at Y {bp.LINK_HOLE_Y}, z {bp.LINK_HOLE_Z:.1f} (h {bp.LINK_HOLE_Z + VEL + H_FLAT:.1f}); '
    f'underside over the side walls is the pad at z=0 = h {H_FLAT + VEL:.1f} (rounded: r 3 on -X, r 2 on +X)')

# thickness
front_t = -np.percentile(wf[:, 2], 2)
out(f'THICKNESS: front shell {front_t:.2f} below the seam (2nd percentile; deepest {-wf[:, 2].min():.2f}); console at the flat {H_FLAT + front_t:.1f}, at the hump crest {P[jpk] + front_t:.1f}; '
    f'backpack top at h {H_FLAT + VEL + bp.TOP:.1f} -> console + backpack {H_FLAT + VEL + bp.TOP + front_t:.1f} mm overall; backpack stands {bp.TOP + VEL:.1f} off the flat, '
    f'{bp.TOP + VEL - (P[jpk] - H_FLAT):.1f} above the hump crest')

# note file
note = {
    'file': 'gbc-back-heightmap.npy', 'shape_rows_cols': [NY, NX], 'spacing_mm': G,
    'value': 'mm that the outer back surface stands proud of the back shell seam plane (plane fitted to the top of the outer wall); NaN = no surface (outside the outline, cartridge slot opening, strap hole)',
    'axes': 'array[row, col]; row -> Y = (row + 0.5) * 0.5 mm down from the console top edge; col -> X = -40 + (col + 0.5) * 0.5 mm across, 0 = console centre, +X = link-port/volume side (right-hand side when looking at the back, top up) = backpack.py design frame',
    'cell_value': 'outermost (max) of four 0.25 mm samples of the scan mesh inside each 0.5 mm cell',
    'origin_first_cell_centre_mm': {'X': X0 + G / 2, 'Y': Y0G + G / 2},
    'flat_back_level_mm': round(H_FLAT, 3),
    'source_file': 'gbc-back-heightmap-source.npy: 0 = no surface, 1 = measured (scan), 2 = ESTIMATED battery door',
    'battery_door_estimate': 'The scan has no battery door. Door cells (X %.1f..%.1f, Y %.1f..%.1f) are filled with the longitudinal profile measured on the shell crests either side of the opening (|X| 30.2-31.2), extruded straight across. Justified by the shell just above and below the door being flat across the width to ~0.1 mm, and by the carrying-box floor being a pure extrusion of the same shape. The carrying-box hump is %.2f mm taller than the scanned crests, so the real door may stand up to ~0.3-0.5 mm proud of this estimate; door ribs/latch detail unknown.' % (
        XS[idr.min()] - G / 2, XS[idr.max()] + G / 2, YS[jd.min()] - G / 2, YS[jd.max()] + G / 2, -best[2]),
    'scan_levelling': 'seam plane y = %.5f x + %.5f z + %.3f in BackScanQuad.obj coordinates; X = -(x - %.3f), Y = z - (%.3f)' % (
        M['plane'][0], M['plane'][1], M['plane'][2], float(M['xc']), float(M['ztop'])),
}
with open(os.path.join(HERE, 'gbc-back-heightmap.json'), 'w') as fjs:
    json.dump(note, fjs, indent=1)
np.savez(S + '/fit.npz', h=h, source=source, U=U, T=T, gap=gap, pad=pad, P=P, H_FLAT=H_FLAT, door=door)
with open(S + '/ports.json', 'w') as fjs:
    json.dump(dict(ports=ports, front_t=float(front_t)), fjs)
out('wrote heightmap, note and scratch fit.npz')
