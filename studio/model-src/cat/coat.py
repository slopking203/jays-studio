"""The orange tabby coat, worked out in the standing pose and painted onto the texture sheets.
   sheet channels: R = how dark the tabby marking is, G = how much cream, B = light and dark of single hairs"""
import sys, numpy as np
from scipy.ndimage import map_coordinates, distance_transform_edt, gaussian_filter
from PIL import Image
from shape import grad, TAIL, EYE
rng = np.random.default_rng(5)
_N = [rng.random((48, 48, 48)).astype(np.float32) for _ in range(4)]
def noise(p, f, ch=0):
    return map_coordinates(_N[ch], [(p[..., 0] * f) % 48, (p[..., 1] * f) % 48, (p[..., 2] * f) % 48], order=1, mode='grid-wrap') - .5
def fbm(p, f, ch=0): return noise(p, f, ch) + .5 * noise(p * 1.03 + 7.1, 2 * f, ch) + .25 * noise(p * .97 + 3.3, 4 * f, ch)
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def band(x, period, duty, soft=.10):                 # soft dark bands of the given share
    u = np.abs(((x / period) % 1) - .5) * 2           # 1 at the band centre edge, 0 mid
    return 1 - sm(duty - soft * 2, duty + soft * 2, u)

def regions(p):
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    # head: a sphere around the skull; tail: behind the rump; legs: low
    hd = sm(.070, .052, np.linalg.norm((p - np.array([0, .306, .226])) * [1, 1, .95], axis=-1))
    hd = np.maximum(hd, sm(.332, .340, y))
    tl = sm(-.179, -.195, z) * sm(.09, .11, y)
    leg = sm(.150, .118, y) * (1 - tl)
    return hd, tl, leg

def flow(p):
    """which way the hair lies"""
    hd, tl, leg = regions(p); x, y, z = p[..., 0], p[..., 1], p[..., 2]
    f = np.stack([.25 * np.sign(x) * np.abs(x) / .05, -.38 - 0 * x, -1 + 0 * x], -1)
    thigh = sm(.215, .15, y) * sm(-.06, -.12, z)
    f += thigh[..., None] * np.array([0, -1.0, .25])
    sh = sm(.20, .14, y) * sm(.04, .09, z); f += sh[..., None] * np.array([0, -1.2, .4])
    f = f * (1 - leg[..., None]) + leg[..., None] * np.array([0, -1, .05])
    nose = np.array([0, .300, .276]); r = p - nose; r /= np.linalg.norm(r, axis=-1, keepdims=True) + 1e-6
    r = r + np.array([0, .15, -.5]) * sm(.31, .33, y)[..., None]
    f = f * (1 - hd[..., None]) + r * hd[..., None]
    t = TAIL[-1] - TAIL[0]; t = t / np.linalg.norm(t)
    f = f * (1 - tl[..., None]) + t * tl[..., None]
    return f / np.linalg.norm(f, axis=-1, keepdims=True)

def tail_s(p):
    best = np.full(p.shape[:-1], 9.); s = np.zeros(p.shape[:-1]); acc = 0
    for a, b in zip(TAIL[:-1], TAIL[1:]):
        ab = b - a; L = np.linalg.norm(ab); t = np.clip((p - a) @ ab / L ** 2, 0, 1); d = np.linalg.norm(p - a - t[..., None] * ab, axis=-1)
        m = d < best; best = np.where(m, d, best); s = np.where(m, acc + t * L, s); acc += L
    return s

def coat(p, n):
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]; sg = np.sign(p[..., 0])
    hd, tl, leg = regions(p)
    q = p.copy(); q[..., 0] = p[..., 0] + sg * .0                      # the two sides differ a little
    w = fbm(q + sg[..., None] * .13, 38, 0); w2 = fbm(q + sg[..., None] * .2, 95, 1)
    # flank: narrow bars that lean back, wander and break up
    down = np.clip((.285 - y) / .13, 0, 1)
    s = z + .30 * (y - .22) * (1 + 1.6 * sm(0, -.16, z)) + (.019 - .009 * sm(-.05, -.11, z)) * w + .004 * w2
    fl = band(s, .0262, .47 - .10 * down, .13)
    fl *= sm(.36, .62, .62 + .40 * sm(-.05, -.11, z) + .50 * fbm(q * [1, .55, 1], 60, 2) + .16 * (1 - down)) * sm(.118, .150, y + .02 * w)
    spine = (1 - sm(.0055, .012, x + .006 * w)) * sm(.24, .262, y)
    side = (1 - sm(.0030, .0075, np.abs(x - .021 + .006 * w))) * sm(.25, .268, y) * .75 * sm(-.05, .15, .15 + w)
    body = np.maximum(np.maximum(fl, spine), side)
    # legs: rings, stronger outside
    lg = band(y + .25 * z * 0 + .010 * w + .002 * w2, .0245, .42, .14) * sm(.035, .06, y) * (.55 + .45 * sm(-.3, .5, n[..., 0] * sg)) * sm(-.35, .1, .2 + w)
    t = tail_s(p); tr = band(t + .006 * w, .040, .50, .12); tr = np.maximum(tr, sm(.262, .285, t)); tr *= sm(-.75, .1, n[..., 1] + .25)* .5 + .5
    # face: the M, lines back over the crown, two streaks across the cheek
    m = 0
    back = sm(.258, .247, z) * sm(.318, .327, y)
    for c, wd in ((0.0, .0022), (.0085, .0026), (.0185, .0030)):
        cx = c * (1 + .35 * sm(.25, .20, z)) + .0035 * w
        m = np.maximum(m, (1 - sm(wd * .6, wd * 1.7, np.abs(x - cx))) * back)
    a = np.arctan2(y - .3135, -(z - .245)); r = np.hypot(y - .3135, z - .245)
    for c, wd in ((-.10, .10), (-.62, .11)):
        m = np.maximum(m, (1 - sm(wd * .7, wd * 1.8, np.abs(a - c + 1.6 * w * .12 - .15 * (r - .02) / .04))) * sm(.010, .016, r) * sm(.070, .050, r) * sm(.017, .025, x))
    m = np.maximum(m, sm(.3, .7, band(np.linalg.norm(p - np.array([0, .29, .27]), axis=-1) + .004 * w, .0165, .36, .16)) * sm(.232, .215, z) * .55 * sm(.27, .285, y))
    T = body * (1 - leg) + lg * leg
    T = T * (1 - tl) + tr * tl; T = T * (1 - hd) + m * hd
    # cream: muzzle, chin, round the eyes, chest, belly, toes
    er = np.linalg.norm(np.stack([x, y, z], -1) - EYE, axis=-1)
    muz = sm(.0275, .0200, np.linalg.norm((np.stack([x, y, z], -1) - np.array([.007, .2875, .268])) * [1, 1.15, 1], axis=-1))
    ring = sm(.0180, .0130, er) * .5
    chin = sm(.283, .276, y + .01 * w) * hd
    bib = sm(.4, .85, n[..., 2]) * sm(.21, .24, y + .02 * w) * sm(.110, .14, z) * (1 - hd) * .8 + sm(.272, .262, y) * sm(.16, .19, z) * .8 * (1 - leg)
    belly = sm(-.45, -.85, n[..., 1] + .25 * w) * (1 - leg) * (1 - tl) * .9
    inner = sm(-.2, -.8, n[..., 0] * sg) * leg * .6
    toe = sm(.030, .012, y + .02 * w) * .55
    C = np.clip(np.maximum.reduce([muz, ring, chin, bib, belly, inner, toe]) + .35 * w2 * 0, 0, 1)
    T = T * (1 - .9 * C)
    # the mouth: a fine line down from the nose, then out to both sides
    front = sm(.262, .268, z) * hd; yl = .2862 - .0042 * np.sin(np.clip(x / .0135, 0, 1) * 2.6)
    line = np.maximum((1 - sm(.0004, .0012, np.abs(y - yl))) * (1 - sm(.0125, .0150, x)), (1 - sm(.0004, .0011, x)) * sm(.2855, .2868, y) * sm(.2985, .297, y)) * front
    T = np.maximum(T, line * .95); C = C * (1 - line)
    T = np.maximum(T, sm(.0130, .0117, er) * .6)               # dark rims of the eyes
    return T, np.where(er < .0130, 0, C)

def hairs(p, n):
    """line integral of fine noise along the hair direction: gives strands that follow the coat"""
    acc = np.zeros(p.shape[:-1], np.float32); q = p.copy(); wt = 0
    for k in range(15):
        f = flow(q); f = f - n * np.sum(f * n, -1, keepdims=True); f /= np.linalg.norm(f, axis=-1, keepdims=True) + 1e-6
        f = f + .22 * np.stack([noise(q, 210, i) for i in range(3)], -1)
        c = 1 - abs(k - 7) / 9; acc += c * (noise(q, 1050, 3) + .55 * noise(q, 560, 2)); wt += c
        q = q + f * .00095
    clump = fbm(p, 150, 1)
    return acc / wt * 1.35 + .16 * clump

def raster(uv, tri, p, N):
    """bind position for every texel"""
    P = np.zeros((N, N, 3)); M = np.zeros((N, N), bool)
    for t in range(len(tri)):
        a, b, c = uv[t] * N; lo = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int); hi = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int)
        lo = np.maximum(lo, 0); hi = np.minimum(hi, N)
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(D) < 1e-9: continue
        w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / D; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / D; w0 = 1 - w1 - w2
        e = -.12; ok = (w0 > e) & (w1 > e) & (w2 > e); inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        ys, xs = Y[ok].astype(int), X[ok].astype(int)
        put = inside[ok] | ~M[ys, xs]
        v = (w0[..., None] * p[tri[t, 0]] + w1[..., None] * p[tri[t, 1]] + w2[..., None] * p[tri[t, 2]])[ok]
        P[ys[put], xs[put]] = v[put]; M[ys[put], xs[put]] = True
    return P, M

if __name__ == "__main__":
    name, N, q = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    z = np.load('work/low_%s.npz' % name); SS = 2 if name == 'lite' else 1
    P, M = raster(z['uv'], z['tri'], z['p'], N * SS)
    p = P[M]; n = grad(p); T, C = coat(p, n); H = hairs(p, n)
    im = np.zeros((N * SS, N * SS, 3), np.float32); im[M] = np.stack([T, C, np.clip(.5 + H, 0, 1)], -1)
    i = distance_transform_edt(~M, return_distances=False, return_indices=True); im = im[i[0], i[1]]
    if SS > 1: im = im.reshape(N, SS, N, SS, 3).mean((1, 3))
    im = Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)); pass
    im.save('../../model/cat-%s.webp' % name, quality=q, method=6)
    import os; print(name, M.mean(), os.path.getsize('../../model/cat-%s.webp' % name))
