"""Parse the scan OBJs into .npy caches (vertices, and quad face indices so the surface can be
rasterised without holes). Nothing in the OBJ is executed; only 'v ' and 'f ' lines are read.
Usage: python -I fitcheck_cache.py <reference dir> <scratch dir>"""
import sys, os, numpy as np
ref, out = sys.argv[1], sys.argv[2]
for name in ('BackScanQuad', 'FrontScanQuad'):
    dv, df = os.path.join(out, name + '.npy'), os.path.join(out, name + '-faces.npy')
    if os.path.exists(dv) and os.path.exists(df):
        continue
    vs, fs = [], []
    with open(os.path.join(ref, 'gbc-scan', name + '.obj'), 'rb') as f:
        for line in f:
            if line[:2] == b'v ':
                vs.append(line[2:].split()[:3])
            elif line[:2] == b'f ':
                idx = [int(t.split(b'/')[0]) - 1 for t in line[2:].split()]
                if len(idx) == 3:
                    idx.append(idx[2])
                fs.append(idx[:4])
    v = np.array(vs, dtype=np.float64)
    f = np.array(fs, dtype=np.int32)
    np.save(dv, v); np.save(df, f)
    print(name, v.shape, f.shape, v.min(0).round(2), v.max(0).round(2))
