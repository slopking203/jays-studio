"""Soft things come to rest: blankets, pillows and towels are dropped as cloth onto the real furniture, with gravity, contact and
   friction, until they lie still. The resting shapes are saved, so the page only loads ordinary shapes.
   python settle.py bed|sofa|bench|bath|kitchen|entry|pouf      writes settled/NAME.npz (V local vertices, R flat layout, F faces)"""
import os, sys, time, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(HERE, "settled")
import bpy, bmesh, numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
SC = None; T0 = time.time()


def log(*a): print("%5.0fs" % (time.time() - T0), *a, flush=True)


# ---- meshes in and out
def world(o):
    """An object of the apartment as plain world-space points and faces."""
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); mw = np.array(o.matrix_world)
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]; F = [tuple(p.vertices) for p in me.polygons]; e.to_mesh_clear(); return V, F


def to_world(o, V): m = np.array(o.matrix_world); return np.asarray(V) @ m[:3, :3].T + m[:3, 3]


def near(names, V, pad=.25):
    """Everything solid close to V, except the things named."""
    lo, hi = V.min(0) - pad, V.max(0) + pad; out = []
    for o in SC.objects:
        if o.type not in ("MESH", "CURVE") or o.name.startswith("Block.") or any(o.name == n or (n.endswith("*") and o.name.startswith(n[:-1])) for n in names): continue
        q = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
        if (q.max(0) > lo).all() and (q.min(0) < hi).all(): out.append((o.name,) + world(o))
    return out


def normals(V, F):
    N = np.zeros_like(V); F4 = np.array([f if len(f) == 4 else tuple(f) + (f[-1],) for f in F]) if any(len(f) > 4 for f in F) is False else None
    if F4 is None:
        for f in F:
            n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); N[list(f)] += n
    else:
        n = np.cross(V[F4[:, 2]] - V[F4[:, 0]], V[F4[:, 3]] - V[F4[:, 1]]); n = np.where((F4[:, 2] == F4[:, 3])[:, None], np.cross(V[F4[:, 1]] - V[F4[:, 0]], V[F4[:, 2]] - V[F4[:, 0]]), n)
        for k in range(4): np.add.at(N, F4[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


from phys import drop, Solids  # noqa: E402


# ---- cloth shapes
def sheet(w, l, step):
    """A flat piece of cloth: grid coordinates (across, along), and its faces."""
    nu, nv = max(2, round(w / step)), max(2, round(l / step)); u, v = np.meshgrid(np.linspace(0, w, nu + 1), np.linspace(0, l, nv + 1), indexing="ij"); i = np.arange((nu + 1) * (nv + 1)).reshape(nu + 1, nv + 1)
    F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); return u.ravel(), v.ravel(), F, (nu + 1, nv + 1)


def nz(P, scale, seed): return np.array([noise.noise(Vector((float(a), float(b), 0)) * scale + Vector((seed * 5.1, seed * 2.3, seed * 7.7))) for a, b in P])


def along(path, d):
    """Points along a polyline at distances d; and the direction square to it."""
    p = np.array(path, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; d = np.clip(d, 0, s[-1]); q = np.stack([np.interp(d, s, p[:, k]) for k in range(p.shape[1])], 1); e = .004
    t = np.stack([np.interp(np.minimum(d + e, s[-1]), s, p[:, k]) - np.interp(np.maximum(d - e, 0), s, p[:, k]) for k in range(p.shape[1])], 1); return q, t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)


def smooth_field(x, F, n):
    E = np.array(F); a = np.concatenate([E[:, 0], E[:, 1], E[:, 2], E[:, 3]]); b = np.concatenate([E[:, 1], E[:, 2], E[:, 3], E[:, 0]]); A = np.r_[a, b]; B = np.r_[b, a]; k = np.bincount(A, minlength=len(x)); x = x.astype(float)
    for _ in range(n):
        s = np.zeros_like(x); np.add.at(s, A, x[B]); x = .5 * x + .5 * (s.T / np.maximum(k, 1)).T
    return x


def thicken(V, F, u, v, shape, T, puff=0., seed=0, soft=2):
    """A cloth sheet gets its real thickness, with rounded hems. Returns points, faces and a flat layout for the picture sheet."""
    F = np.array(F); N = normals(V, F); N = smooth_field(N, F, soft); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); w, l = u.max(), v.max(); d = np.minimum(np.minimum(u, w - u), np.minimum(v, l - v))
    h = T * np.sqrt(np.clip(1 - (1 - np.minimum(d / max(T * 1.3, 1e-6), 1)) ** 2, .10, 1)); h = h * (1 + puff * nz(np.stack([u, v], 1), 9.0, seed)) if puff else h; n = len(V)
    A = V + N * h[:, None]; B = V - N * h[:, None]; i = np.arange(n).reshape(shape); loop = np.r_[i[:, 0], i[-1, 1:], i[-2::-1, -1], i[0, -2:0:-1]]; k = np.roll(loop, -1); rim = np.stack([loop, loop + n, k + n, k], 1)
    R = np.r_[np.stack([u, v, np.full(n, T)], 1), np.stack([u, v, np.full(n, -T)], 1)]; Q = np.r_[F, F[:, ::-1] + n, rim]; W = np.r_[A, B]
    f0 = rim[0]; c = np.cross(R[f0[1]] - R[f0[0]], R[f0[2]] - R[f0[0]]); mid = R[f0].mean(0) - np.array([w / 2, l / 2, 0])
    if c @ mid < 0: Q[len(F) * 2:] = Q[len(F) * 2:, ::-1]
    return W, Q, R


def press(V, F, onto, depth=.016, n=4, slack=.002, most=.016):
    """The soft thing underneath gives way where something lies on it."""
    N = normals(V, F); D = np.zeros(len(V)); trees = [BVHTree.FromPolygons(v.tolist(), [list(q) for q in f]) for _, v, f in onto]
    for i in range(len(V)):
        o = Vector(V[i] - N[i] * depth); d = Vector(N[i])
        for t in trees:
            h = t.ray_cast(o, d, depth + slack)
            if h[0] is not None and h[1].dot(d) < -.1: D[i] = max(D[i], depth + slack - h[3])
    D = np.minimum(D, most); K = np.maximum(D, smooth_field(D, F, n)) if all(len(q) == 4 for q in F) else D; log("   pressed in up to %.0f mm" % (K.max() * 1000)); return V - N * K[:, None]


def tidy(V, F, R, reach=.075, rounds=10):
    """The four corners of a pillow crumple into a hard little knot; a real one stays soft and round there."""
    x, y = np.abs(R[:, 0]), np.abs(R[:, 1]); w = np.clip(1.3 - np.hypot(x.max() - x, y.max() - y) / reach, 0, 1)[:, None]; Q = V.copy()
    for _ in range(rounds): Q = Q + w * (smooth_field(Q, F, 1) - Q)
    return Q


def shrunk(name, V, F, by): return (name, V, F, by)        # what lies on it may sink in this far


def through(V, F, solids, tol=.002):
    """How deep any point of the cloth sits inside a solid: the check that nothing cuts through."""
    worst = 0; who = ""; cnt = 0
    for q in solids:
        n, v, f = q[:3]; t = BVHTree.FromPolygons(np.asarray(v).tolist(), [list(q) for q in f])
        for p in V:
            h = t.find_nearest(Vector(p), .06)
            if h[0] is None: continue
            s = (Vector(p) - h[0]).dot(h[1])
            if s < -tol: cnt += 1
            if s < -worst: worst = -s; who = n
    return "%d points inside, deepest %.1f mm %s" % (cnt, worst * 1000, who)


def save(name, V, F, R, mat=None):
    """V in world space; stored in the object's own space."""
    o = SC.objects[name]; m = np.linalg.inv(np.array(o.matrix_world)); L = V @ m[:3, :3].T + m[:3, 3]; os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(os.path.join(OUT, name + ".npz"), V=L.astype(np.float32), F=np.array(F, np.int32), R=np.asarray(R, np.float32)); log("saved", name, len(V), "points")


def scene(skip=()):
    global SC
    import build, wear
    import rest; SC, M = build.build_all(wear=False); wear.creased(SC); print("resting:", rest.apply(SC, skip)); return SC


def current(name, got): return got.get(name) or world(SC.objects[name])


from settle_jobs import JOBS  # noqa: E402
if __name__ == "__main__":
    for j in sys.argv[1:]:
        T0 = time.time(); scene(JOBS[j][0]); log("apartment built"); JOBS[j][1](sys.modules["__main__"]); log(j, "done")
