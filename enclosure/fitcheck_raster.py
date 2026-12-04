"""Depth rasteriser shared by the fit-check scripts: project triangles on a plane and keep the
nearest (min) or farthest (max) depth at each sample point."""
import numpy as np

def tris_from_quads(v, f):
    t = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
    t = t[(t[:, 1] != t[:, 2])]
    return v[t]                                   # (n, 3, 3)

def raster(tri, ua, va, da, u0, v0, step, nu, nv, mode='min'):
    """tri (n,3,3); ua/va/da = axis indices for grid-u, grid-v, depth. Samples at cell centres
    u0+(i+.5)*step. Returns (nv, nu) array, nan where nothing was hit."""
    U, V, D = tri[..., ua], tri[..., va], tri[..., da]
    out = np.full((nv, nu), np.inf if mode == 'min' else -np.inf)
    op = np.minimum if mode == 'min' else np.maximum
    i0 = np.ceil((U.min(1) - u0) / step - 0.5).astype(int); i1 = np.floor((U.max(1) - u0) / step - 0.5).astype(int)
    j0 = np.ceil((V.min(1) - v0) / step - 0.5).astype(int); j1 = np.floor((V.max(1) - v0) / step - 0.5).astype(int)
    den = (V[:, 1] - V[:, 2]) * (U[:, 0] - U[:, 2]) + (U[:, 2] - U[:, 1]) * (V[:, 0] - V[:, 2])
    ok = (i1 >= i0) & (j1 >= j0) & (np.abs(den) > 1e-12)
    for di in range(int((i1 - i0)[ok].max()) + 1 if ok.any() else 0):
        for dj in range(int((j1 - j0)[ok].max()) + 1):
            s = ok & (i0 + di <= i1) & (j0 + dj <= j1)
            if not s.any():
                continue
            ii, jj = (i0 + di)[s], (j0 + dj)[s]
            pu, pv = u0 + (ii + 0.5) * step, v0 + (jj + 0.5) * step
            Us, Vs, Ds, dn = U[s], V[s], D[s], den[s]
            a = ((Vs[:, 1] - Vs[:, 2]) * (pu - Us[:, 2]) + (Us[:, 2] - Us[:, 1]) * (pv - Vs[:, 2])) / dn
            b = ((Vs[:, 2] - Vs[:, 0]) * (pu - Us[:, 2]) + (Us[:, 0] - Us[:, 2]) * (pv - Vs[:, 2])) / dn
            c = 1 - a - b
            e = -1e-9
            hit = (a >= e) & (b >= e) & (c >= e) & (ii >= 0) & (ii < nu) & (jj >= 0) & (jj < nv)
            d = a * Ds[:, 0] + b * Ds[:, 1] + c * Ds[:, 2]
            op.at(out, (jj[hit], ii[hit]), d[hit])
    out[~np.isfinite(out)] = np.nan
    return out
