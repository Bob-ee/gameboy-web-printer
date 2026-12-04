import numpy as np, rv, json
from fit import H, SRC, HF, g, gx0, gx1, gy0, gy1, nx, ny
from PIL import Image, ImageDraw
lob, lol = np.load(rv.HERE + '/lower_env.npy'); lo = np.minimum(lob, lol); foot = np.isfinite(lo)
xs = gx0 + (np.arange(nx) + .5) * g; ys = gy0 + (np.arange(ny) + .5) * g
def cons_on_grid(dx=0.0, dy=0.0, rot=0.0):
    """console surface (mm above flat back) sampled at pack-grid points when the PACK is displaced by (dx, dy) and rotated rot deg about pad centre (0, 42.5)"""
    X, Y = np.meshgrid(xs, ys)
    c, s = np.cos(np.radians(rot)), np.sin(np.radians(rot))
    Xc = (X - 0) * c - (Y - 42.5) * s + dx; Yc = (X - 0) * s + (Y - 42.5) * c + 42.5 + dy
    i = np.floor((Xc + 40) / .5).astype(int); j = np.floor(Yc / .5).astype(int)
    ok = (i >= 0) & (i < 160) & (j >= 0) & (j < 268)
    out = np.full(X.shape, np.nan); out[ok] = H[j[ok], i[ok]] - HF
    src = np.zeros(X.shape, int); src[ok] = SRC[j[ok], i[ok]]
    return out, src
cons, src = cons_on_grid()
X, Y = np.meshgrid(xs, ys)
pad = foot & (np.abs(lo) < 0.02)
print('footprint %.0f mm2 (x %.2f..%.2f, y %.2f..%.2f)' % (foot.sum() * g * g, xs[foot.any(0)].min() - g / 2, xs[foot.any(0)].max() + g / 2, ys[foot.any(1)].min() - g / 2, ys[foot.any(1)].max() + g / 2))
print('velcro face (z = 0 +-0.02): %.0f mm2, x %.2f..%.2f, y %.2f..%.2f' % (pad.sum() * g * g, xs[pad.any(0)].min() - g / 2, xs[pad.any(0)].max() + g / 2, ys[pad.any(1)].min() - g / 2, ys[pad.any(1)].max() + g / 2))
cp = cons[pad]; print('  console under the velcro face: mean %+.3f, min %+.3f, max %+.3f mm rel. flat level; share within +-0.15: %.1f%%, within +-0.5: %.1f%%; NaN cells %d' % (np.nanmean(cp), np.nanmin(cp), np.nanmax(cp), (np.abs(cp) <= .15).mean() * 100, (np.abs(cp) <= .5).mean() * 100, np.isnan(cp).sum()))
print('  lowest point of the pack: z = %.2f (pack frame; flat back is at -velcro)' % np.nanmin(lo[foot]))
rest = foot & ~pad
for vel in (3.0, 2.5, 2.0, 1.5):
    gap = lo - (cons - vel)
    gr = gap[rest & np.isfinite(cons)]
    jm, im = np.unravel_index(np.nanargmin(np.where(rest, gap, np.nan)), gap.shape)
    print('velcro %.1f: outside the pad: min gap %.2f at (x %.1f, y %.1f), 1%% %.2f, 5%% %.2f, median %.2f, 95%% %.2f; cells < 0.5 mm: %.0f mm2; < 0: %.0f mm2' % (vel, np.nanmin(gr), xs[im], ys[jm], *np.percentile(gr, [1, 5, 50, 95]), (gr < .5).sum() * g * g, (gr < 0).sum() * g * g))
print('  over ESTIMATED door cells: min gap @3mm %.2f' % np.nanmin((lo - (cons - 3))[foot & (src == 2)]) if (foot & (src == 2)).any() else '  no footprint over door cells')
print('  footprint over no-surface cells (off the console / openings): %.0f mm2' % ((foot & np.isnan(cons)).sum() * g * g))
# misplacement study: pack stuck on off-position
print('misplacement (pack shifted / rotated on the console), min gap outside pad on 3 mm and the velcro thickness at which the skirt touches first:')
for dx, dy, rot in [(0, 0, 0), (1, 0, 0), (-1, 0, 0), (2, 0, 0), (-2, 0, 0), (0, 1, 0), (0, -1, 0), (0, 2, 0), (0, -2, 0), (0, 3, 0), (0, 0, 1), (0, 0, -1), (0, 0, 2), (0, 0, -2), (1, 1, 1), (-1.5, 1.5, -1.5)]:
    c2, _ = cons_on_grid(dx, dy, rot); gap = lo - (c2 - 3.0); mg = np.nanmin(gap[foot]); mgr = np.nanmin(gap[rest])
    jm, im = np.unravel_index(np.nanargmin(np.where(foot, gap, np.nan)), gap.shape)
    print('  dx %+.1f dy %+.1f rot %+.1f deg: min gap anywhere %.2f at (%.1f, %.1f) %s -> skirt/pad touches when velcro < %.2f mm' % (dx, dy, rot, mg, xs[im], ys[jm], 'PAD' if pad[jm, im] else 'skirt', 3 - mg))
# gap map picture at 3 mm
gap = lo - (cons - 3.0)
img = np.full((ny, nx, 3), 255, np.uint8)
con = np.isfinite(cons); img[con] = (225, 220, 235)
def colour(v):
    v = np.clip(v, 0, 6); r = np.clip(255 - (v - 3) * 85, 0, 255); gg = np.clip(v * 85, 0, 255) if True else 0
    return np.stack([np.where(v < 1.0, 230, np.where(v < 2.0, 240, np.where(v < 3.5, 120, 90))), np.where(v < 1.0, 40, np.where(v < 2.0, 170, np.where(v < 3.5, 190, 140))), np.where(v < 1.0, 40, np.where(v < 2.0, 40, np.where(v < 3.5, 90, 220)))], -1)
sel = foot & con; img[sel] = colour(gap[sel]); img[pad & con] = (60, 60, 60); img[foot & ~con] = (150, 150, 255)
im_ = Image.fromarray(img).resize((nx * 3, ny * 3), Image.NEAREST); d = ImageDraw.Draw(im_)
d.text((6, 6), 'gap on 3 mm velcro, looking at the back (x right = link side, y down). dark = velcro face; red <1.0; orange 1-2; green 2-3.5; blue >3.5; pale blue = pack beyond console/opening', fill=(0, 0, 0), font=rv.font(13))
im_.save(rv.HERE + '/F1_gapmap.png'); print('wrote F1_gapmap.png')
np.save(rv.HERE + '/lo.npy', lo)
