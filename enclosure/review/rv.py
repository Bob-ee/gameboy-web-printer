"""Review helpers. Reads the exported STLs only (never imports backpack_v3.py, so nothing is rebuilt or written)."""
import os, json, numpy as np, trimesh, manifold3d as m3
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ENC = os.path.dirname(HERE); STL = os.path.join(ENC, 'stl')
# constants re-typed from the script header (inputs, not results)
Y_AX, Z_AX = 41.1, 14.45
X0, XE = -40.85, 40.85
def raw(name): return trimesh.load(os.path.join(STL, name), process=True)
def body_design(v):  # stl -> design (x, y, z); derived from the placement file, verified by chirality.py
    return np.c_[v[:, 2] - 40.85, 69.68070220947266 - v[:, 0], v[:, 1] - 5.5]
def lid_design(v, sh=(5.339864253997803, 87.75, 40.849998474121094)):
    return np.c_[sh[2] - v[:, 2], sh[1] - v[:, 1], v[:, 0] - sh[0]]
def design(name):
    m = raw(name)
    f = body_design if 'body' in name else lid_design
    sh = (5.5, 87.75, 40.849998474121094) if 'feel' in name else (5.339864253997803, 87.75, 40.849998474121094)
    v = f(m.vertices) if 'body' in name else lid_design(m.vertices, sh)
    return trimesh.Trimesh(v, m.faces[:, ::-1], process=False)   # one reflection -> flip winding
def man(m): return m3.Manifold(m3.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def polys(cs):
    out = None
    for c in cs.to_polygons():
        if len(c) < 3: continue
        p = Polygon(c).buffer(0)
        out = p if out is None else out.symmetric_difference(p)
    return out if out is not None else Polygon()
def section(m, axis, val):
    """Section of trimesh m at coordinate axis=val; returns shapely geometry in the two remaining axes (cyclic order kept simple: (a,b) = other axes ascending)."""
    o = [i for i in range(3) if i != axis]
    v = np.c_[m.vertices[:, o[0]], m.vertices[:, o[1]], m.vertices[:, axis]]
    f = m.faces if axis != 1 else m.faces[:, ::-1]
    t = trimesh.Trimesh(v, f, process=False)
    if t.volume < 0: t.invert()
    return polys(man(t).slice(float(val)))
def font(s):
    for p in ('/System/Library/Fonts/Helvetica.ttc', '/System/Library/Fonts/Supplemental/Arial.ttf'):
        try: return ImageFont.truetype(p, s)
        except Exception: pass
    return ImageFont.load_default()
class Canvas:
    def __init__(s, u0, u1, v0, v1, sc=14, flipv=True, title=''):
        s.u0, s.v0, s.v1, s.sc, s.flipv = u0, v0, v1, sc, flipv
        s.W, s.H = int((u1 - u0) * sc), int((v1 - v0) * sc) + 40
        s.im = Image.new('RGB', (s.W, s.H), (250, 250, 247)); s.d = ImageDraw.Draw(s.im, 'RGBA')
        s.d.text((8, 6), title, fill=(0, 0, 0), font=font(20))
        for u in np.arange(np.ceil(u0 / 5) * 5, u1, 5):
            s.d.line([s.p(u, v0), s.p(u, v1)], fill=(0, 0, 0, 25)); s.d.text((s.p(u, v0)[0] + 2, s.H - 16) if flipv else (s.p(u, v0)[0] + 2, 42), '%g' % u, fill=(90, 90, 90), font=font(12))
        for v in np.arange(np.ceil(v0 / 5) * 5, v1, 5):
            s.d.line([s.p(u0, v), s.p(u1, v)], fill=(0, 0, 0, 25)); s.d.text((2, s.p(u0, v)[1] - 14), '%g' % v, fill=(90, 90, 90), font=font(12))
    def p(s, u, v):
        return ((u - s.u0) * s.sc, 40 + ((s.v1 - v) if s.flipv else (v - s.v0)) * s.sc)
    def poly(s, g, fill, outline=(0, 0, 0, 255)):
        if g is None or g.is_empty: return
        for q in getattr(g, 'geoms', [g]):
            if q.geom_type != 'Polygon': continue
            layer = Image.new('RGBA', s.im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
            d.polygon([s.p(*c) for c in q.exterior.coords], fill=fill)
            for h in q.interiors: d.polygon([s.p(*c) for c in h.coords], fill=(0, 0, 0, 0))
            s.im.paste(Image.alpha_composite(s.im.convert('RGBA'), layer).convert('RGB')); s.d = ImageDraw.Draw(s.im, 'RGBA')
            if outline:
                s.d.line([s.p(*c) for c in q.exterior.coords], fill=outline, width=1)
                for h in q.interiors: s.d.line([s.p(*c) for c in h.coords], fill=outline, width=1)
    def line(s, pts, fill=(0, 0, 0), width=1): s.d.line([s.p(*c) for c in pts], fill=fill, width=width)
    def text(s, u, v, t, fill=(0, 0, 0), size=13): s.d.text(s.p(u, v), t, fill=fill, font=font(size))
    def save(s, name): s.im.save(os.path.join(HERE, name)); print('wrote', name)
