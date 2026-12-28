"""A small cloth physics engine (position based, many tiny steps). Cloth is points joined by threads; every step they fall, the
   threads pull back to length, folds resist, layers keep each other's thickness apart, and whatever touches furniture stays
   outside it and is held by friction. Only numpy; Blender is used to read the furniture."""
import numpy as np, time
from mathutils import Vector
from mathutils.bvhtree import BVHTree
BAND = .045


class Solids:
    """All the furniture near the cloth as one field: how far is each place from the nearest surface, minus inside."""
    def __init__(s, solids, lo, hi, h):
        s.lo = np.array(lo, float); s.h = h; s.n = np.ceil((np.array(hi) - s.lo) / h).astype(int) + 1; D = np.full(s.n, BAND, np.float32); ax = [s.lo[k] + np.arange(s.n[k]) * h for k in range(3)]
        for q in solids:
            name, v, f = q[:3]; by = q[3] if len(q) > 3 else 0.; v = np.asarray(v, float); a = np.clip(np.floor((v.min(0) - BAND - s.lo) / h).astype(int), 0, s.n); b = np.clip(np.ceil((v.max(0) + BAND - s.lo) / h).astype(int) + 1, 0, s.n)
            if (b <= a).any(): continue
            t = BVHTree.FromPolygons(v.tolist(), [list(k) for k in f]); near = t.find_nearest; ray = t.ray_cast; top = float(v[:, 2].max()) + .01; Z = ax[2][a[2]:b[2]]; zl = Z.tolist(); down = Vector((0, 0, -1)); x0, y0 = v[:, 0].min(), v[:, 1].min(); x1, y1 = v[:, 0].max(), v[:, 1].max()
            for i in range(a[0], b[0]):
                x = float(ax[0][i]) + 1.3e-5
                for j in range(a[1], b[1]):
                    y = float(ax[1][j]) + 1.7e-5; col = [BAND] * len(zl); hits = []
                    if x0 < x < x1 and y0 < y < y1:
                        z = top
                        while True:
                            r = ray(Vector((x, y, z)), down)
                            if r[0] is None: break
                            hits.append(r[0][2]); z = r[0][2] - 1e-5
                            if len(hits) > 60: break
                    if len(hits) % 2: hits = []
                    for k, z in enumerate(zl):
                        r = near(Vector((x, y, z)), BAND)
                        if r[0] is not None: col[k] = r[3]
                        if hits and sum(1 for c in hits if c > z) % 2: col[k] = -col[k]
                    d = D[i, j, a[2]:b[2]]; np.minimum(d, np.array(col, np.float32) + by, out=d)
        s.D = D; g = np.stack(np.gradient(D, h), -1); s.G = g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-6)

    def at(s, P):
        q = np.clip((P - s.lo) / s.h, 0, s.n - 1.001); i = q.astype(int); f = q - i; d = 0.; g = 0.
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2]); k = (i[:, 0] + a, i[:, 1] + b, i[:, 2] + c); d = d + w * s.D[k]; g = g + w[:, None] * s.G[k]
        return d, g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)


def colours(E):
    """Threads in groups that share no point, so each group can be solved at once."""
    used = {}; c = np.empty(len(E), int)
    for n, (a, b) in enumerate(E.tolist()):
        ua, ub = used.get(a, 0), used.get(b, 0); m = ua | ub; k = 0
        while m >> k & 1: k += 1
        c[n] = k; used[a] = ua | 1 << k; used[b] = ub | 1 << k
    return [E[c == k] for k in range(c.max() + 1)]


def threads(F, X):
    """Edges, the diagonals of each cell, and the longer threads across every fold line."""
    F = np.array([tuple(f) if len(f) == 4 else tuple(f) + (f[-1],) for f in F]); e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]], 1); e = np.unique(e, axis=0); e = e[e[:, 0] != e[:, 1]]; dg = np.unique(np.sort(np.r_[F[:, [0, 2]], F[:, [1, 3]]], 1), axis=0); dg = dg[dg[:, 0] != dg[:, 1]]
    opp = {}; bend = set()
    for a, b, c, d in F.tolist():
        for p, q, r, s in ((a, b, d, c), (b, c, a, d), (c, d, b, a), (d, a, c, b)):      # edge p-q; r sits across from p, s across from q
            if p == q or r == s: continue
            k = (p, q) if p < q else (q, p); v = (r, s) if p < q else (s, r); o = opp.get(k)
            if o is None: opp[k] = v
            else:
                for m, n in zip(o, v):
                    if m != n: bend.add((min(m, n), max(m, n)))
    return e, dg, np.array(sorted(bend), int)


def pairs(P, r):
    """Every two points closer than r."""
    c = np.floor((P - P.min(0)) / r).astype(np.int64) + 1; n = c.max(0) + 2; key = (c[:, 0] * n[1] + c[:, 1]) * n[2] + c[:, 2]; o = np.argsort(key, kind="stable"); k = key[o]; A = []; B = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                off = (dx * n[1] + dy) * n[2] + dz
                if off < 0: continue
                lo = np.searchsorted(k, k + off, "left"); hi = np.searchsorted(k, k + off, "right"); m = hi - lo; t = m.sum()
                if not t: continue
                a = np.repeat(np.arange(len(k)), m); b = np.arange(t) - np.repeat(np.cumsum(m) - m, m) + np.repeat(lo, m); w = a < b if off == 0 else slice(None); A.append(o[a[w]]); B.append(o[b[w]])
    a = np.concatenate(A); b = np.concatenate(B); d = P[a] - P[b]; w = (d * d).sum(1) < r * r; return a[w], b[w]


def drop(V, F, solids, R=None, seconds=2.5, gap=.006, rub=.6, shear=3e3, bend=60., stretch=None, damp=1.5, self_gap=0., pin=None, move=None, pressure=0., fill=None, field=None, h=.012, pad=(.12, .12, .45), dt=1 / 600, log=print, calm=.8, g=9.81, load=None, glue=None, stuffing=0.):
    """Lets the cloth fall and come to rest. shear, bend, stretch are how hard it resists (per kilo); pressure is air inside, stuffing pulls a cushion back toward its own shape. pin: 0 free, 1 held."""
    P = np.array(V, float); X = P if R is None else np.asarray(R, float); F = np.array([tuple(f) if len(f) == 4 else tuple(f) + (f[-1],) for f in F]); n = len(P); t0 = time.time(); w = np.ones(n) if pin is None else (np.asarray(pin) < .5).astype(float)
    S = field or Solids(solids, P.min(0) - np.array(pad), P.max(0) + np.array([pad[0], pad[1], .08]), h); log("   furniture read %.0fs, %d points" % (time.time() - t0, n)); e, dg, bd = threads(F, X); G = []
    for E, k in ((e, stretch), (dg, shear), (bd, bend)):
        a = 0. if k is None else 1 / (k * dt * dt)
        for c in colours(E): G.append((c[:, 0], c[:, 1], np.linalg.norm(X[c[:, 0]] - X[c[:, 1]], axis=1), a))
    if glue is not None:                                        # stitches: two points held together
        for c in colours(np.asarray(glue)): G.append((c[:, 0], c[:, 1], np.zeros(len(c)), 0.))
    Y = P - P.mean(0); v = np.zeros_like(P); steps = int(seconds / dt); A = np.array([0, 0, -g]); pr = None; last = P.copy(); tri = np.r_[F[:, [0, 1, 2]], F[:, [0, 2, 3]]]; t0 = time.time()
    if pressure: q = np.einsum("ij,ij->i", X[tri[:, 0]], np.cross(X[tri[:, 1]], X[tri[:, 2]])).sum() / 6
    for it in range(steps):
        late = it / steps; dm = damp if late < calm else damp + 25 * (late - calm) / (1 - calm); a = A
        if pressure:
            c = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]) / 6; N = np.stack([np.bincount(tri.ravel(), np.repeat(c[:, k], 3), n) for k in range(3)], 1); q = np.einsum("ij,ij->i", P[tri[:, 0]] - P.mean(0), c * 6).sum() / 6; a = A + N * (pressure * min(8., (fill / max(q, fill * .3)) ** 5) * n / np.linalg.norm(c, axis=1).sum() / 3)
        if load is not None: a = a + load(P)
        O = P; v = (v + a * dt) * np.exp(-dm * dt); sp = np.linalg.norm(v, axis=1, keepdims=True); v = v * np.minimum(1, 3.0 / np.maximum(sp, 1e-9)); P = P + v * dt * w[:, None]
        if move is not None: P = move(P, late)
        for i, j, L, al in G:
            d = P[i] - P[j]; l = np.sqrt((d * d).sum(1)); wi, wj = w[i], w[j]; s = (l - L) / np.maximum((wi + wj + al) * l, 1e-9); s = np.where(wi + wj > 0, s, 0)[:, None] * d; P[i] -= s * wi[:, None]; P[j] += s * wj[:, None]
        if stuffing:
            c = P.mean(0); U, _, T = np.linalg.svd((P - c).T @ Y); D = np.diag([1, 1, np.sign(np.linalg.det(U @ T))]); P = P + min(1, stuffing * dt * dt) * (Y @ (U @ D @ T).T + c - P)
        if self_gap:
            if it % 12 == 0:
                i, j = pairs(P, self_gap * 1.5); L = np.minimum(self_gap, np.linalg.norm(X[i] - X[j], axis=1) * .98) if R is None or True else self_gap; far = L > self_gap * .6; pr = (i[far], j[far], L[far])
            i, j, L = pr; d = P[i] - P[j]; l = np.sqrt((d * d).sum(1)); k = l < L
            if k.any():
                i, j, d, l, L = i[k], j[k], d[k], l[k], L[k]; s = (.5 * (L - l) / np.maximum(l, 1e-9))[:, None] * d; r = (P[i] - O[i]) - (P[j] - O[j]); nn = d / np.maximum(l, 1e-9)[:, None]; r = r - (r * nn).sum(1)[:, None] * nn; s = s - .25 * r; c = np.bincount(np.r_[i, j], minlength=n); c = np.maximum(c, 1)[:, None] ** .7
                P = P + np.stack([np.bincount(i, s[:, m], n) - np.bincount(j, s[:, m], n) for m in range(3)], 1) / c * w[:, None]
        d, N = S.at(P); k = np.nonzero((d < gap) & (w > 0))[0]
        if len(k):
            pen = (gap - d[k])[:, None]; Q = P[k] + N[k] * pen; m = Q - O[k]; m = m - (m * N[k]).sum(1)[:, None] * N[k]; ml = np.linalg.norm(m, axis=1, keepdims=True); hold = np.minimum(1, rub * np.maximum(pen, 9.81 * dt * dt) / np.maximum(ml, 1e-12)); P[k] = Q - m * hold
        v = (P - O) / dt
        if (it + 1) % 300 == 0: log("   %.1fs in, moved %.1f mm in the last half second   (%.0fs)" % ((it + 1) * dt, np.abs(P - last).max() * 1000, time.time() - t0)); last = P.copy()
    s = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / np.maximum(np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1), 1e-9); d, _ = S.at(P); log("   threads stretched to %.2f-%.2f of their length, closest point to furniture %.1f mm (wanted %.1f)" % (np.percentile(s, 1), np.percentile(s, 99), d.min() * 1000, gap * 1000)); return P
