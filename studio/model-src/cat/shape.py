"""The cat's body as a distance field, in its standing pose. x left, y up, z forward, metres."""
import numpy as np

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)

def cone(p, a, b, ra, rb):                      # capsule with two radii
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)
def ell(p, c, r):
    r = np.asarray(r, float); q = (p - np.asarray(c, float)); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)

TORSO = np.array([  # z, centre y, half width, half height: rump, loin, belly, ribs, front of the chest
    [-0.190, .224, .012, .018], [-0.178, .224, .034, .042], [-0.155, .219, .048, .057], [-0.122, .212, .054, .066], [-0.080, .208, .053, .067],
    [-0.040, .204, .056, .070], [0.000, .199, .060, .074], [0.045, .197, .061, .077], [0.085, .199, .057, .078], [0.118, .206, .050, .071],
    [0.145, .217, .043, .059], [0.166, .228, .032, .043], [0.182, .236, .014, .022]])
from scipy.interpolate import PchipInterpolator
_T = PchipInterpolator(TORSO[:, 0], TORSO[:, 1:], axis=0)
def torso(p):
    z = np.clip(p[..., 2], TORSO[0, 0], TORSO[-1, 0]); s = _T(z)
    dy = p[..., 1] - s[..., 0]
    e = 2.25                                                  # a touch squarer than an ellipse
    u = (np.abs(p[..., 0] / s[..., 1]) ** e + np.abs(dy / s[..., 2]) ** e) ** (1 / e)
    d = (u - 1) * np.minimum(s[..., 1], s[..., 2])
    ez = np.abs(p[..., 2] - z)
    return np.where(ez > 0, np.hypot(np.maximum(d, 0), ez), d * .92)

TAIL = np.array([[0, .244, -.163], [0, .239, -.205], [0, .224, -.244], [0, .203, -.280], [0, .180, -.314], [0, .158, -.349], [0, .139, -.386], [0, .125, -.425], [0, .118, -.467]])
TAILR = [.0190, .0166, .0155, .0150, .0147, .0144, .0140, .0128, .0085]

EYE = np.array([.0202, .3125, .2508]); EYER = .0108
EARB = np.array([.0275, .3340, .2130]); EART = np.array([.0445, .3745, .2090])

def ear(p):                                                    # one ear, on the +x side
    up = EART - EARB; H = np.linalg.norm(up); up = up / H
    out = np.array([.50, .10, .86]); out -= up * (out @ up); out /= np.linalg.norm(out)   # the way the ear opens
    side = np.cross(up, out)
    q = p - EARB; h = (q @ up) / H; w = q @ side; d = q @ out
    hh = np.clip(h, -0.4, 1)
    W = .0215 * (1 - np.clip(hh, 0, 1)) ** .72 * (1 + .25 * np.clip(hh, 0, 1)) + .0012
    # a shell curved like a leaf: the sheet bends forward at both sides
    sheet = d - (.55 * w * w / .0205 - .004) * np.clip(1.15 - hh * .5, 0, 2) * 1.6
    body = smax(np.abs(sheet) - (.0030 - .0014 * np.clip(hh, 0, 1)), (np.abs(w) - W) * .8, .0022)
    return smax(body, np.maximum(h - 1, -h - .25) * H, .002)

# joints of a front leg: top of the shoulder blade, point of the shoulder, elbow, wrist, ball of the paw
FL = dict(sh=(.031, .246, .082), pt=(.038, .176, .132), el=(.040, .131, .067), wr=(.037, .045, .091), pw=(.037, .012, .104))
# and of a hind leg: hip, knee, hock, ball of the foot
HL = dict(hp=(.032, .208, -.133), kn=(.046, .134, -.078), hk=(.040, .072, -.175), bl=(.040, .012, -.147))

def head(p):                                                   # p has |x| already
    d = ell(p, (0, .3085, .2170), (.0445, .0385, .0455))
    d = smin(d, ell(p, (.0260, .2945, .2290), (.0225, .0215, .0260)), .014)          # cheeks
    d = smin(d, cone(p, (0, .3200, .2380), (0, .3035, .2690), .0170, .0085), .012)    # bridge of the nose
    d = smin(d, ell(p, (0, .2905, .2570), (.0215, .0150, .0200)), .010)               # muzzle
    d = smin(d, ell(p, (.0102, .2898, .2675), (.0122, .0102, .0110)), .006)           # whisker pads
    d = smin(d, ell(p, (0, .2795, .2605), (.0110, .0075, .0105)), .006)               # chin
    d = smin(d, ell(p, (0, .2995, .2768), (.0056, .0040, .0048)), .003)               # nose
    d = smin(d, ell(p, (.0195, .3270, .2430), (.0120, .0060, .0100)), .010)           # brow
    d = smax(d, -(np.linalg.norm(p - EYE - np.array([.001, 0, .002]), axis=-1) - .0100), .0035)   # eye sockets
    return smin(d, ear(p), .007)

class Bind:                                                     # the standing pose: every part where it was drawn
    at = staticmethod(lambda bone, v: np.asarray(v, float)); back = staticmethod(lambda bone, p: p)
def fore(p, F, L, k):
    """shoulder and front leg, in two pieces: what blends into the trunk, and what stands clear of it"""
    f = lambda v: np.array(v) * [k, 1, 1]; S, U, A, W = "scap" + L, "uarm" + L, "farm" + L, "fpaw" + L
    q = F.back(S, p) * [k, 1, 1]; t = np.array(FL["pt"]) - FL["sh"]; t = t / np.linalg.norm(t); o = np.array([0, -t[2], t[1]])      # the blade lies along the bone
    q = q - (np.array(FL["sh"]) * .56 + np.array(FL["pt"]) * .44 + [.006, 0, 0]); q = np.stack([q[..., 0], q @ t, q @ o], -1)
    up = ell(q, (0, 0, 0), (.0235, .052, .034))
    up = smin(up, cone(p, F.at(S, f(FL["pt"])), F.at(U, f(FL["pt"]) * .6 + f(FL["el"]) * .4), .0250, .0235), .018)
    up = smin(up, cone(p, F.at(S, f((.037, .205, .078))), F.at(U, f((.040, .140, .066))), .0265, .0180), .018)                     # triceps
    lo = cone(p, F.at(U, f(FL["pt"])), F.at(U, f(FL["el"])), .0215, .0195)
    lo = smin(lo, cone(p, F.at(A, f(FL["el"])), F.at(A, f((.0385, .088, .080))), .0200, .0168), .003)
    lo = smin(lo, cone(p, F.at(A, f((.0385, .088, .080))), F.at(A, f(FL["wr"])), .0168, .0134), .003)
    return up, smin(lo, cone(p, F.at(W, f(FL["wr"])), F.at(W, f((.037, .016, .098))), .0136, .0128), .003)
def hind(p, F, L, k):
    f = lambda v: np.array(v) * [k, 1, 1]; T, S, M = "thigh" + L, "shin" + L, "meta" + L
    up = cone(p, F.at(T, f(HL["hp"])), F.at(T, f(HL["kn"])), .0445, .0285)
    up = smin(up, ell(F.back(T, p), f((.0355, .178, -.122)), (.0275, .052, .046)), .020)
    up = smin(up, cone(p, F.at(T, f((.027, .196, -.166))), F.at(S, f((.0440, .116, -.116))), .0250, .0110), .026)                   # hamstring
    lo = cone(p, F.at(S, f(HL["kn"])), F.at(S, f((.0435, .108, -.119))), .0262, .0190)
    lo = smin(lo, cone(p, F.at(S, f((.0435, .108, -.119))), F.at(S, f(HL["hk"])), .0190, .0116), .003)
    return up, smin(lo, cone(p, F.at(M, f(HL["hk"])), F.at(M, f((.040, .017, -.149))), .0120, .0118), .003)
def neck(p, F):
    d = smin(cone(p, F.at("chest", (0, .230, .112)), F.at("neck2", (0, .256, .154)), .0520, .0420), cone(p, F.at("neck2", (0, .256, .154)), F.at("head", (0, .288, .200)), .0420, .0370), .004)
    return smin(d, smin(cone(p, F.at("chest", (0, .207, .140)), F.at("neck2", (0, .236, .172)), .0370, .0325), cone(p, F.at("neck2", (0, .236, .172)), F.at("head", (0, .264, .199)), .0325, .0280), .004), .032)

def body(p0):
    p = p0.copy(); p[..., 0] = np.sqrt(p0[..., 0] ** 2 + 1e-8)
    d = smin(torso(p), neck(p, Bind), .034)
    up, lo = fore(p, Bind, "L", 1); d = smin(smin(d, up, .026), smin(lo, paw(p, FL["pw"][0], .1110), .007), .014)
    up, lo = hind(p, Bind, "L", 1); d = smin(smin(d, up, .032), smin(lo, paw(p, HL["bl"][0], -.1370), .007), .018)
    t = 1e3
    for i in range(len(TAIL) - 1): t = np.minimum(t, cone(p, TAIL[i], TAIL[i + 1], TAILR[i], TAILR[i + 1])) if i else cone(p, TAIL[0], TAIL[1], TAILR[0], TAILR[1])
    d = smin(d, t, .022)
    return smin(d, head(p), .014)

def paw(p, x, z):
    d = ell(p, (x, .0115, z), (.0150, .0118, .0190))
    for dx, dz in ((-.0088, .0135), (-.0032, .0180), (.0032, .0180), (.0088, .0135)):
        d = smin(d, ell(p, (x + dx, .0088, z + dz), (.0050, .0082, .0075)), .0030)
    return np.maximum(d, -p[..., 1])                            # flat soles

def grad(p, e=4e-4, fn=body):
    g = np.stack([fn(p + np.eye(3)[i] * e) - fn(p - np.eye(3)[i] * e) for i in range(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)
