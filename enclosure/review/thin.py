"""Features thinner than 2 perimeters (0.84) and thinner than one line (0.42) in the print layers of the raw STLs."""
import numpy as np, rv
for name in ('backpack3-body.stl', 'backpack3-lid.stl'):
    m = rv.raw(name); mm = rv.man(m); zmax = m.bounds[1][2]
    print('==', name)
    agg = {}
    for z in np.arange(0.1, zmax, 1.0):
        s = rv.polys(mm.slice(float(z)))
        for r, tag in ((0.21, '<0.42'), (0.42, '<0.84')):
            t = s.difference(s.buffer(-r, join_style=2).buffer(r, join_style=2)).buffer(-0.02)
            for g in getattr(t, 'geoms', [t]):
                if g.is_empty or g.area < 0.05: continue
                key = (tag, tuple(np.round(np.array(g.bounds) / 1.0).astype(int)))
                agg.setdefault(key, []).append((float(z), g.area))
    for (tag, bd), v in sorted(agg.items()):
        zs = [a for a, _ in v]
        print('  %s  stl-bounds~%s  z %.1f..%.1f (%d layers sampled)  area/layer %.2f mm2' % (tag, bd, min(zs), max(zs), len(zs), np.mean([a for _, a in v])))
