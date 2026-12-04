"""Level the back-shell scan on its seam plane and resample it into the backpack's design frame.
Usage: python -I fitcheck_surface.py <scratch dir>     (needs fitcheck_cache.py to have run)
Writes <scratch>/measured.npz: h (mm proud of the seam plane, nan = no surface/open), on a 0.5 mm grid.
Design frame: X across, 0 = console centre, +X = link-port side; Y = mm down from the console's top edge."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fitcheck_raster import tris_from_quads, raster

G = 0.5
X0, Y0G, NX, NY = -40.0, 0.0, 160, 268          # grid: cell (j, i) centre = (X0 + (i+.5)G, Y0G + (j+.5)G)

def grid_xy():
    return X0 + (np.arange(NX) + 0.5) * G, Y0G + (np.arange(NY) + 0.5) * G

def seam_plane(v, f, lo=1.0):
    """Fit a plane to the seam face = top of the outer wall. Returns (a, b, c): y = a x + b z + c."""
    t = tris_from_quads(v, f)
    g = 0.25
    x0, z0 = v[:, 0].min() - 1, v[:, 2].min() - 1
    nu, nv = int((np.ptp(v[:, 0]) + 2) / g), int((np.ptp(v[:, 2]) + 2) / g)
    top = raster(t, 0, 2, 1, x0, z0, g, nu, nv, 'max')
    xs, zs = x0 + (np.arange(nu) + .5) * g, z0 + (np.arange(nv) + .5) * g
    pts = []
    for j in range(nv):                          # outermost 1 mm of wall on each side of every row
        ok = np.where(np.isfinite(top[j]))[0]
        if len(ok) < 40:
            continue
        for sl in (ok[1:5], ok[-5:-1]):
            k = sl[np.argmax(top[j, sl])]
            pts.append((xs[k], zs[j], top[j, k]))
    p = np.array(pts)
    keep = np.ones(len(p), bool)
    for _ in range(8):                           # notches and rounded ends sit below the seam: reject low points
        A = np.c_[p[keep, 0], p[keep, 1], np.ones(keep.sum())]
        c = np.linalg.lstsq(A, p[keep, 2], rcond=None)[0]
        r = p[:, 2] - (p[:, 0] * c[0] + p[:, 1] * c[1] + c[2])
        s = max(r[keep].std(), 0.03)
        keep = (r > -2.5 * s) & (r < 2.5 * s)
    return c, r[keep].std(), keep.sum(), len(p)

if __name__ == '__main__':
    S = sys.argv[1]
    v, f = np.load(S + '/BackScanQuad.npy'), np.load(S + '/BackScanQuad-faces.npy')
    c, sd, n, ntot = seam_plane(v, f)
    print(f'back seam plane: y = {c[0]:.5f} x + {c[1]:.5f} z + {c[2]:.3f}; rms {sd:.3f} mm on {n}/{ntot} rim points; '
          f'tilt {np.degrees(np.arctan(c[0])):.2f} deg across, {np.degrees(np.arctan(c[1])):.2f} deg along')
    xc = (v[:, 0].min() + v[:, 0].max()) / 2
    ztop = v[:, 2].min()
    print(f'outline: width {np.ptp(v[:, 0]):.2f}, length {np.ptp(v[:, 2]):.2f}, centre x {xc:.3f}, top z {ztop:.3f}')
    hv = (c[0] * v[:, 0] + c[1] * v[:, 2] + c[2]) - v[:, 1]            # height above seam plane
    w = np.c_[-(v[:, 0] - xc), v[:, 2] - ztop, hv]                    # design frame (X, Y, h)
    t = tris_from_quads(w, f)
    q = raster(t, 0, 1, 2, X0, Y0G, G / 2, NX * 2, NY * 2, 'max')     # outermost surface, 0.25 mm samples
    inner = raster(t, 0, 1, 2, X0, Y0G, G / 2, NX * 2, NY * 2, 'min')
    with np.errstate(all='ignore'):
        blocks = q.reshape(NY, 2, NX, 2)
        h = np.nanmax(blocks, axis=(1, 3))                             # outermost of the 4 samples
        hmean = np.nanmean(blocks, axis=(1, 3))
        cover = np.isfinite(blocks).mean(axis=(1, 3))
    np.savez(S + '/measured.npz', h=h, hmean=hmean, cover=cover, hq=q, plane=c, xc=xc, ztop=ztop)
    np.save(S + '/back_design_pts.npy', w)
    print('grid', h.shape, 'cells with surface', int(np.isfinite(h).sum()), 'max h', np.nanmax(h).round(2))
