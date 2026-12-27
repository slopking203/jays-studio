"""Folded poses pinch a skinned mesh, so for each resting pose this works out how far every point must move to lie on the
   body as it would really look there: the same volumes, each carried by its own bone. Written as small offsets."""
import json, sys, numpy as np
import shape as S
from shape import cone, smin, TORSO, _T, TAIL, TAILR, FL, HL
from rig import BONES, TRUNK
I = {n: i for i, (n, _, _) in enumerate(BONES)}
POSE = json.load(open('work/posed.json'))
Z0 = np.array([b[1][2] for b in BONES[:TRUNK]]); Z1 = np.array([b[2][2] for b in BONES[:TRUNK]]); MID = (Z0 + Z1) / 2      # the stretch of back that each trunk bone carries
def along(z):                                                   # how much each trunk bone has a say at z
    w = np.exp(-((np.asarray(z)[:, None] - MID) / .030) ** 2) + 1e-9; return w / w.sum(1)[:, None]
# what the trunk does in each pose beyond bending: soft parts spread when weight rests on them. z -> width, height, shift down
bump = lambda z, c, w: np.exp(-((z - c) / w) ** 2)
GIRTH = {
 'sit': lambda z: (1 + .16 * bump(z, -.06, .06) - .05 * bump(z, .09, .04), 1 + .07 * bump(z, -.03, .06), .006 * bump(z, -.03, .05)),
 'groom': lambda z: (1 + .16 * bump(z, -.06, .06), 1 + .07 * bump(z, -.03, .06), .006 * bump(z, -.03, .05)),
 'loaf': lambda z: (1 + .22 * bump(z, -.03, .09), 1 + 0 * z, 0 * z), 'curl': lambda z: (1.03 + 0 * z, 1.05 + 0 * z, 0 * z), 'side': lambda z: (1 - .04 * bump(z, -.02, .08), 1 + .08 * bump(z, -.02, .08), 0 * z)}
def frames(name):
    m = np.array(POSE[name]).reshape(-1, 3, 4); return m[:, :, :3], m[:, :, 3]
class Posed:
    def __init__(s, name):
        R, T = s.R, s.T = frames(name); z = np.linspace(TORSO[0, 0] + .004, TORSO[-1, 0] - .004, 44); st = _T(z); gw, gh, gd = GIRTH[name](z)
        c = np.stack([0 * z, st[:, 0] - gd, z], -1); W = along(z)
        s.c = np.einsum('ij,jab,ib->ia', W, R[:TRUNK], c) + W @ T[:TRUNK]; A = np.einsum('ij,jab->iab', W, R[:TRUNK]); u, _, v = np.linalg.svd(A); s.A = u @ v
        s.r = st[:, 1:] * np.stack([gw, gh], -1); s.z = z
    def torso(s, p):
        a, b = s.c[:-1], s.c[1:]; ab = b - a
        L2 = (ab ** 2).sum(-1); t = np.clip(np.einsum('nka,ka->nk', p[:, None] - a, ab) / L2, 0, 1); q = p[:, None] - a - t[..., None] * ab
        k = np.argmin((q ** 2).sum(-1), 1); n = np.arange(len(p)); t = t[n, k]; q = q[n, k]
        A = s.A[k] * (1 - t)[:, None, None] + s.A[k + 1] * t[:, None, None]; r = s.r[k] * (1 - t)[:, None] + s.r[k + 1] * t[:, None]
        l = np.einsum('nab,na->nb', A, q); u = (np.abs(l[:, 0] / r[:, 0]) ** 2.25 + np.abs(l[:, 1] / r[:, 1]) ** 2.25) ** (1 / 2.25)
        end = ((k == 0) & (t <= 0)) | ((k == len(a) - 1) & (t >= 1))
        return np.where(end, np.hypot(np.maximum((u - 1) * r.min(1), 0), l[:, 2]), (u - 1) * r.min(1) * .92)
    def at(s, bone, v): i = I[bone]; return s.R[i] @ np.asarray(v, float) + s.T[i]
    def back(s, bone, p): i = I[bone]; return (p - s.T[i]) @ s.R[i]
    def __call__(s, p):
        d = smin(s.torso(p), S.neck(p, s), .034)
        for L, k in (("L", 1), ("R", -1)):
            up, lo = S.fore(p, s, L, k); d = smin(smin(d, up, .026), lo, .012)
            up, lo = S.hind(p, s, L, k); d = smin(smin(d, up, .024), lo, .012)
        for i in range(2): d = smin(d, cone(p, s.at("tail%d" % i, TAIL[i]), s.at("tail%d" % i, TAIL[i + 1]), TAILR[i], TAILR[i + 1]), .018)
        return d
def fgrad(fn, p, e=6e-4):
    g = np.stack([fn(p + np.eye(3)[i] * e) - fn(p - np.eye(3)[i] * e) for i in range(3)], -1); return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)

def settle(name, p, n, W, tri, floor=.0015):
    B, T = frames(name); A = np.einsum('ij,jab->iab', W, B); v = np.einsum('iab,ib->ia', A, p) + W @ T; vn = np.einsum('iab,ib->ia', A, n); vn /= np.linalg.norm(vn, axis=1)[:, None] + 1e-9
    f = Posed(name)
    whole = ["hips", "sp1", "sp2", "sp3", "sp4", "chest", "neck1", "neck2"] + [b + L for L in "LR" for b in ("scap", "uarm", "thigh")]; half = [b + L for L in "LR" for b in ("shin", "farm")] + ["neck3", "tail0"]
    free = np.clip((W[:, [I[b] for b in whole]].sum(1) + .65 * W[:, [I[b] for b in half]].sum(1)) * 1.15 - .1, 0, 1)
    nb = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); nb = np.concatenate([nb, nb[:, ::-1]]); deg = np.bincount(nb[:, 0], minlength=len(p))[:, None]
    # skin that lies on the trunk when standing starts from where the trunk carries it, not where the legs drag it
    ws = along(p[:, 2])
    At = np.einsum('ij,jab->iab', ws, B[:TRUNK]); vt = np.einsum('iab,ib->ia', At, p) + ws @ T[:TRUNK]
    b = np.clip(1.6 - np.abs(S.torso(p)) / .006, 0, 1) * np.clip((p[:, 2] + .18) / .03, 0, 1) * np.clip((.15 - p[:, 2]) / .03, 0, 1) * np.clip((p[:, 1] - .122) / .006, 0, 1)
    vtn = np.einsum('iab,ib->ia', At, n); vn2 = vn * (1 - b)[:, None] + vtn * b[:, None]; vn2 /= np.linalg.norm(vn2, axis=1)[:, None] + 1e-9
    def smooth(d): o = np.zeros_like(d); np.add.at(o, nb[:, 0], d[nb[:, 1]]); return o / np.maximum(deg, 1)
    x = v * (1 - b)[:, None] + vt * b[:, None]
    for it in range(26):
        g = fgrad(f, x); d = f(x); face = np.maximum(np.clip((np.einsum('ij,ij->i', g, vn2) + .15) / .4, 0, 1), np.clip(d / .003 - 1, 0, 1))
        x = x - (np.clip(d, -.012, .012) * .8 * free * face)[:, None] * g; x[:, 1] = np.maximum(x[:, 1], floor)
        D = x - v; k = .55 if it < 20 else .2; D = D * (1 - k) + smooth(D) * k; D *= np.minimum(1, free * 3)[:, None]; x = v + D
        if it < 23: m = np.clip(np.linalg.norm(D, axis=1) / .012, 0, 1) * np.minimum(1, free * 2) * .5; x += (smooth(x) - x) * m[:, None]      # creased skin evens itself out
    g = fgrad(f, x)
    for it in range(6):                                        # and a last pass over what moved the most, straight in and out only, so the stripes stay where they are
        m = np.clip(np.linalg.norm(x - v, axis=1) / .014, 0, 1) * np.minimum(1, free * 2) * np.clip((x[:, 1] - .006) / .02, 0, 1) * .6; x += g * (np.einsum('ij,ij->i', g, smooth(x) - x) * m)[:, None]
    x[:, 1] = np.where(free > .02, np.maximum(x[:, 1], floor), x[:, 1])
    # normals of the settled shape
    fn = np.cross(x[tri[:, 1]] - x[tri[:, 0]], x[tri[:, 2]] - x[tri[:, 0]]); N = np.zeros_like(x)
    for i in range(3): np.add.at(N, tri[:, i], fn)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
    if np.einsum('ij,ij->i', N, vn).mean() < 0: N = -N
    D = x - v; print(name, 'moved mean %.1f max %.1f mm' % (np.linalg.norm(D, axis=1).mean() * 1e3, np.linalg.norm(D, axis=1).max() * 1e3))
    return D, (N - vn) * np.clip(np.linalg.norm(D, axis=1) / .002, 0, 1)[:, None]
