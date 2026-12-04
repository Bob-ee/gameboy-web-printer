import numpy as np, json, rv
H = np.load(rv.ENC + '/gbc-back-heightmap.npy').astype(float); HF = 15.012
np.set_printoptions(linewidth=250, precision=1, suppress=True)
xs = -40 + (np.arange(160) + .5) * .5
def row(y): return H[int(y / .5)] - HF
for y in (30, 33, 36, 41, 45, 48, 50, 55, 58, 62, 66, 70):
    r = row(y); print('y %3d  -x edge x=%s: %s' % (y, xs[:14].round(1)[[0, 2, 4, 6, 8, 10, 12]], r[:14])); print('       +x edge x=%s: %s' % (xs[-14:].round(1)[[0, 2, 4, 6, 8, 10, 12]], r[-14:]))
print('H shape', H.shape, 'first finite col per row y=30:', xs[np.isfinite(H[60])][[0, -1]])
