"""Handedness, my own way: (1) feature triple on the RAW STLs, no designer matrices; (2) a picture of the raw lid STL."""
import numpy as np, trimesh, rv
from PIL import Image
def splat(m, right, up, n=4_000_000, sc=10, name='x.png'):
    right, up = np.array(right, float), np.array(up, float); view = np.cross(right, up)   # towards the viewer (right-handed screen)
    pts, fid = trimesh.sample.sample_surface(m, n, seed=3)
    nr = m.face_normals[fid]
    u, v, d = pts @ right, pts @ up, pts @ view
    iu = ((u - u.min()) * sc).astype(int); iv = ((v.max() - v) * sc).astype(int)
    W, H = iu.max() + 1, iv.max() + 1
    zb = np.full(H * W, -1e9); idx = iv * W + iu
    np.maximum.at(zb, idx, d)
    front = d >= zb[idx] - 0.05
    L = np.array([0.5, 0.6, 0.62]); L /= np.linalg.norm(L)
    sh = np.clip(nr @ (right * L[0] + up * L[1] + view * L[2]), 0, 1) * 0.8 + 0.2
    img = np.full(H * W, 255.0); img[idx[front]] = sh[front] * 255
    Image.fromarray(img.reshape(H, W).astype(np.uint8)).save(rv.HERE + '/' + name); print('wrote', name, W, H)
# ---------- lid, raw STL ----------
lid = rv.raw('backpack3-lid.stl')
print('lid raw: watertight', lid.is_watertight, 'volume', round(lid.volume, 1), '(positive = outward normals, as a slicer needs)')
# roof = the big flat outer face carrying the text. find the largest planar axis-aligned outward face group
n, a, c = lid.face_normals, lid.area_faces, lid.triangles_center
best = None
for k in range(3):
    for s in (1, -1):
        sel = n[:, k] * s > 0.999
        for lev in np.unique(np.round(c[sel][:, k], 1)):
            ar = a[sel][np.round(c[sel][:, k], 1) == lev].sum()
            if best is None or ar > best[0]: best = (ar, k, s, lev)
print('largest flat faces (area, axis, sign, level):', best)
# ---------- body, raw STL ----------
body = rv.raw('backpack3-body.stl')
print('body raw: watertight', body.is_watertight, 'volume', round(body.volume, 1), 'extents', body.extents.round(2))
# bore axis = stl z (the long axis). closed (cap) end vs open end: section area near each end
import manifold3d as m3
mb = rv.man(body)
for z in (0.5, 1.5, 3.0, 40, 80.0, 81.2):
    p = rv.polys(mb.slice(z)); print('  body slice z=%.1f area %.0f mm2, bounds %s' % (z, p.area, np.round(p.bounds, 1)))
# picture of the RAW lid STL from outside its roof (+X of the STL), right-handed screen: right x up = towards viewer
splat(lid, right=(0, 0, -1), up=(0, 1, 0), n=9_000_000, sc=7, name='R01_raw_lid_from_outside_roof.png')
# raw body, seen from the same side of the assembly: body stl axes: +Y is out of the back; find which way is 'up' etc. just render two candidates

