"""What gets dropped where. Each job: (the things it settles, how)."""
import math, numpy as np, os
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__))


def root(S, piece): return np.array(S.SC.objects[piece].matrix_world)


def put(m, P): return np.asarray(P, float) @ m[:3, :3].T + m[:3, 3]


def cushion_drop(S, name, loc, rot, others, folds=None, press=(), **k):
    """A blown-up pillow is stood where it belongs and let go: it slumps, spreads at the bottom and leans on what is behind it."""
    z = np.load(os.path.join(HERE, "folds", (folds or name) + ".npz")); F = z["F"]; o = S.SC.objects[name]
    m = np.array(o.parent.matrix_world @ Matrix.Translation(loc) @ __import__("mathutils").Euler(rot).to_matrix().to_4x4()); V = put(m, z["V"]); R = z["R"].astype(float)
    sol = []
    for n, v, f in S.near([name, *others], V): sol.append(S.shrunk(n, v, f, .010) if n in press else (n, v, f))
    vol = abs(np.einsum("ij,ij->i", V[F[:, 0]] - V.mean(0), np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])).sum()) / 6
    W = S.drop(V, F, sol, log=S.log, **{**dict(seconds=1.6, gap=.004, bend=300., pressure=9., fill=vol * .97, rub=6.0, stuffing=500., pad=(.12, .12, .25)), **k}); W = S.tidy(W, F, R); S.log(name, S.through(W[::3], F, sol)); S.save(name, W, F, R); return W, F


R_ = math.radians
def bed_pillows(S):
    ot = ["Bed.Duvet", "Bed.DuvetFold", "Bed.Throw", "Bed.PillowCharcoal", "Bed.PillowGold", "Bed.PillowL", "Bed.PillowR"]
    cushion_drop(S, "Bed.PillowL", (-.385, .795, .79), (R_(66), 0, R_(3)), ot, press=("Bed.Mattress",)); cushion_drop(S, "Bed.PillowR", (.385, .805, .79), (R_(65), 0, R_(-4)), ot, press=("Bed.Mattress",))


def bed_cushions(S):
    soft = ("Bed.Mattress", "Bed.Duvet", "Bed.PillowL", "Bed.PillowR"); ot = ["Bed.DuvetFold", "Bed.Throw", "Bed.PillowCharcoal", "Bed.PillowGold"]
    a = cushion_drop(S, "Bed.PillowCharcoal", (-.33, .52, .83), (R_(62), 0, R_(-6)), ot, press=soft, stuffing=900.)
    b = cushion_drop(S, "Bed.PillowGold", (.26, .50, .71), (R_(66), 0, R_(8)), ot, press=soft, stuffing=900.); dent(S, "Bed.Duvet", [("a", *a), ("b", *b)]); dent(S, "Bed.PillowL", [("a", *a)]); dent(S, "Bed.PillowR", [("a", *a), ("b", *b)])


def dent(S, name, by, **k):
    """What was lain on gives way."""
    o = S.SC.objects[name]; v, f = S.world(o); z = np.load(os.path.join(HERE, "settled", name + ".npz")) if os.path.exists(os.path.join(HERE, "settled", name + ".npz")) else np.load(os.path.join(HERE, "folds", name + ".npz")); R = z["R"]; R = np.stack([R[:, 0], -R[:, 2], R[:, 1]], 1) if name.startswith("Sofa.Back") and len(R) == len(v) and np.ptp(R[:, 2]) < np.ptp(R[:, 1]) else R; S.save(name, S.press(v, f, by, **k), f, R)


def bed_duvet(S, step=.026, T=.021):
    m = root(S, "Bed"); w, l = 2.14, 2.02; u, v, F, sh = S.sheet(w, l, step); z0 = .60; turn = .40; flat = l - turn       # v runs from the foot to the top edge, which is turned back
    path = [(-1.44, z0), (-1.44 + flat, z0), (-1.44 + flat + .012, z0 + .012), (-1.44 + flat + .012, z0 + .045), (-1.44 + flat, z0 + .057), (-1.44 + flat - turn, z0 + .057)]
    q, t = S.along(path, v); P = np.stack([u - w / 2, q[:, 0], q[:, 1]], 1); f = S.nz(np.stack([u, v], 1), 2.6, 3) * .018 + S.nz(np.stack([u, v], 1), 6.0, 4) * .006; P[:, 2] += f + .02
    a = R_(-1.2); P[:, 0], P[:, 1] = P[:, 0] * math.cos(a) - P[:, 1] * math.sin(a), P[:, 0] * math.sin(a) + P[:, 1] * math.cos(a)
    V = put(m, P); sol = S.near(["Bed.Duvet", "Bed.DuvetFold", "Bed.Throw", "Bed.PillowCharcoal", "Bed.PillowGold"], V, .4)
    W = S.drop(V, F, sol, R=np.stack([u, v, 0 * u], 1), log=S.log, seconds=2.6, gap=T + .002, self_gap=T * 2 + .002, bend=900., shear=2e4, rub=.6)
    S.log("sheet", S.through(W[::5], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, puff=.35, seed=2, soft=3); S.save("Bed.Duvet", W, Q, R)


def bed_throw(S, step=.021, T=.006):
    """The green blanket: a real one's width, tossed across the bed so it gathers, hanging over both sides."""
    m = root(S, "Bed"); w, l = 1.00, 2.30; u, v, F, sh = S.sheet(w, l, step); sq = .70                       # gathered to 70 % of its width
    d = v - l / 2 + .04; x = u / w; n = S.nz(np.stack([v * .9, 0 * v], 1), 1.0, 5)
    A = .036 * (1 + .5 * S.nz(np.stack([u * 2, v * 1.2], 1), 1.0, 8)); ph = 2 * math.pi * 3.5 * (x + .10 * n + .05 * S.nz(np.stack([u, v], 1), 1.6, 9))
    y = (u - w / 2) * sq + .05 * n + .03 * d - .60; P = np.stack([d, y, .70 + A * (1 + np.sin(ph)) + .004 * S.nz(np.stack([u, v], 1), 12, 1)], 1)
    V = put(m, P); sol = [S.shrunk(*s, .006) if s[0] == "Bed.Duvet" else s for s in S.near(["Bed.Throw", "Bed.DuvetFold"], V, .5)]
    W = S.drop(V, F, sol, R=np.stack([u, v, 0 * u], 1), log=S.log, seconds=2.8, gap=T + .001, self_gap=.020, bend=120., shear=4e3, rub=.7)
    S.log("sheet", S.through(W[::5], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, seed=4, soft=1); S.save("Bed.Throw", W, Q, R)
    dent(S, "Bed.Duvet", [("t", W, Q)])


def sofa(S):
    ot = ["Sofa.PillowGold", "Sofa.PillowGreen"]; soft = ("Sofa.SeatL", "Sofa.SeatR", "Sofa.BackCushion0", "Sofa.BackCushion1", "Sofa.ArmL", "Sofa.ArmR"); k = dict(press=soft, stuffing=900.)
    a = cushion_drop(S, "Sofa.PillowGold", (-.60, -.06, .69), (R_(68), 0, R_(9)), ot, **k); b = cushion_drop(S, "Sofa.PillowGreen", (.62, -.08, .69), (R_(66), R_(6), R_(-24)), ot, **k); by = [("a", *a), ("b", *b)]
    for n in soft[:4]: dent(S, n, by)


def bench(S, step=.017, T=.005):
    m = root(S, "Bench"); w, l = .60, .98; u, v, F, sh = S.sheet(w, l, step); sq = .72; q, t = S.along([(-.222, .27), (-.222, .47), (-.19, .505), (.19, .51), (.30, .48), (1.0, .30)], v)
    x = u / w; A = .022 * (1 + .5 * S.nz(np.stack([u * 3, v * 1.5], 1), 1., 3)); ph = 2 * math.pi * 3. * (x + .10 * S.nz(np.stack([v, 0 * v], 1), 1.4, 6)); N = np.stack([t[:, 1], -t[:, 0]], 1) * -1
    off = A * (1 + np.sin(ph)); P = np.stack([.33 + (u - w / 2) * sq - .05 * (v - .5), q[:, 0] + N[:, 0] * off * .6, q[:, 1] + N[:, 1] * off], 1); V = put(m, P); sol = [(*s, .005) if s[0] == "Bench.Cushion" else s for s in S.near(["Bench.Throw"], V, .4)]
    W = S.drop(V, F, sol, R=np.stack([u, v, 0 * u], 1), log=S.log, seconds=2.4, gap=T + .001, self_gap=.0150, bend=110., shear=3e3, rub=.8, h=.010); W, Q, R = S.thicken(W, F, u, v, sh, T, seed=4, soft=3); S.save("Bench.Throw", W, Q, R); dent(S, "Bench.Cushion", [("t", W, Q)])


def over_bar(S, name, bar, axis, room, w, l, front, sq, waves, step, T, amp, tight=None, seconds=1.6, **k):
    """A towel hung over a rail or through a ring: bar is where it hangs, room the direction of the open side."""
    ax = np.array(axis, float); rm = np.array(room, float); up = np.array([0, 0, 1.]); u, v, F, sh = S.sheet(w, l, step); r = k.pop("r", .010); s = v - front                      # s < 0 in front, > 0 behind
    a = np.clip(s / r, -math.pi / 2, math.pi / 2); out = np.stack([-np.sin(a), np.cos(a)], 1); c = np.stack([-np.sin(a) * r, np.cos(a) * r - np.maximum(np.abs(s) - math.pi / 2 * r, 0)], 1); d = np.abs(s); sc = sq if tight is None else tight + (sq - tight) * np.clip(d / tight_len, 0, 1) ** .7
    ph = 2 * math.pi * waves * (u / w + .05 * S.nz(np.stack([u * 4, v * 2], 1), 1., 3)); A = amp * np.where(s > 0, .6, 1.) * (1 + .3 * S.nz(np.stack([u * 9, v * 3], 1), 1., 5)); o = A * (1 + np.sin(ph)) + .001
    P = np.array(bar) + ((u - w / 2) * sc)[:, None] * ax + (c[:, 0] + out[:, 0] * o)[:, None] * rm + (c[:, 1] + out[:, 1] * o)[:, None] * up
    hold = (np.abs(s) < step * .6).astype(float) if tight else None        # squeezed in the ring, it holds there
    sol = S.near([name], P, .06); W = S.drop(P, F, sol, pin=hold, R=np.stack([u, v, 0 * u], 1), log=S.log, seconds=seconds, gap=T + .0008, self_gap=T * 2 + .0012, h=.0035, pad=(.03, .03, .06), rub=k.pop("rub", 1.2), damp=3., **k)
    S.log("sheet", S.through(W[::5], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, seed=4, soft=3); S.save(name, W, Q, R)


tight_len = .25
def dish(S):
    n = next(o.name for o in S.SC.objects if o.name.endswith(".DishTowel")); b, _ = S.world(next(o for o in S.SC.objects if o.name in ("Range.Handle", "Range.Bar", "Range.OvenBar", "Range.HandleBar"))); c = (b.min(0) + b.max(0)) / 2; r = np.ptp(b[:, 2]) / 2; print("bar", c, r)
    over_bar(S, n, (2.381, c[1], c[2]), (1, 0, 0), (0, -1, 0), .42, .62, .37, .84, 2, .011, .0022, .009, r=r + .0035, bend=60., shear=2e3, seconds=2.)


def hand(S):
    from plan import BY1
    over_bar(S, "HandTowel.Towel", (7.20, BY1 + .045, 1.245), (1, 0, 0), (0, 1, 0), .36, .80, .43, .74, 4, .0105, .0030, .014, tight=.27, r=.0105, bend=260., shear=4e3, seconds=1.8)


def curtain(S, step=.0165, T=.0024):
    o = S.SC.objects["Shower.Curtain"]; from plan import CX0
    y = 5.638 - .024; w, l = 1.12, 1.885; u, v, F, sh = S.sheet(w, l, step); n = 9; pitch = .0725; x0 = 7.645 - pitch / 2; ph = 2 * math.pi * n * u / w; A = .044 * (1 - .0 * v)
    P = np.stack([x0 + u / w * n * pitch, y - A * np.cos(ph) * .5 - A * .5 + 0 * u, 2.045 - v], 1); P[:, 1] += .004 * S.nz(np.stack([u * 5, v * 3], 1), 1., 4) * v; P[:, 0] += .012 * S.nz(np.stack([u * 2, v * 1.3], 1), 1., 6) * v
    pin = np.zeros(len(u)); i = np.arange(len(u)).reshape(sh); top = i[:, 0]
    for k in range(n): q = top[np.argmin(np.abs(u[top] - (k + .5) / n * w))]; pin[q] = 1; P[q, 1] = 5.638 + .012; P[q, 0] = 7.645 + k * pitch
    sol = S.near(["Shower.Curtain", "Shower.CurtainRing*"], P, .06); W = S.drop(P, F, sol, R=np.stack([u, v, 0 * u], 1), pin=pin, log=S.log, seconds=2.2, gap=T + .002, self_gap=.0165, bend=160., shear=4e3, h=.012, pad=(.08, .08, .1), damp=2.5)
    S.log("sheet", S.through(W[::5], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, seed=4, soft=1); S.save("Shower.Curtain", W, Q, R)


def folded(S, name, x0, x1, y0, y1, z, T=.0105, step=.019, seed=0, others=()):
    """A bath towel folded in three, laid on the shelf or on the towel below it."""
    d = T * 2 + .004; a, b = y0 + d, y1 - d; s = d / 2; path = [(b - .02, z + d * 1.5), (a, z + d * 1.5), (a - s * .8, z + d * 1.8), (a - s * .8, z + d * 2.2), (a, z + d * 2.5), (b, z + d * 2.5), (b + s, z + d * 2.2), (b + s * 1.6, z + d * 1.5), (b + s, z + d * .8), (b, z + d * .5), (a + .012, z + d * .5)]
    L = np.linalg.norm(np.diff(np.array(path), axis=0), axis=1).sum(); u, v, F, sh = S.sheet(x1 - x0, L, step); q, _ = S.along(path, v); jit = .004 * np.array([math.sin(seed * 2.1), math.cos(seed * 1.3)]); P = np.stack([x0 + u + jit[0] + .003 * S.nz(np.stack([v * 5, 0 * v], 1), 1., seed), q[:, 0] + jit[1] * .5, q[:, 1] + .006 + .003 * S.nz(np.stack([u * 7, v * 7], 1), 1., seed)], 1)
    sol = S.near([name, *others], P, .05); W = S.drop(P, F, sol, R=np.stack([u, v, 0 * u], 1), log=lambda *a: None, seconds=1.1, gap=T + .001, self_gap=T * 2 + .001, bend=500., shear=6e3, rub=1., h=.008, pad=(.05, .05, .06), damp=4.)
    S.log(name, S.through(W[::4], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, puff=.25, seed=seed, soft=2); S.save(name, W, Q, R); import rest; rest.apply(S.SC, [o.name for o in S.SC.objects if o.name != name]); return W[:, 2].max()


def rolled(S, name, x, y0, y1, z, seed, others, r=.060, T=.0075, step=.017):
    p = T * 2 + .003; n = r / p; a = np.linspace(.35 * 2 * math.pi, n * 2 * math.pi, 220); rr = p * a / (2 * math.pi); ph = a + seed * 1.7; path = np.stack([x + rr * np.cos(ph), z + r + rr * np.sin(ph)], 1); L = np.linalg.norm(np.diff(path, axis=0), axis=1).sum(); u, v, F, sh = S.sheet(y1 - y0, L, step); q, _ = S.along(path, v)
    P = np.stack([q[:, 0], y0 + u + .004 * S.nz(np.stack([v * 6, 0 * v], 1), 1., seed), q[:, 1]], 1); sol = S.near([name, *others], P, .05); W = S.drop(P, F, sol, R=np.stack([u, v, 0 * u], 1), log=lambda *a: None, seconds=.9, gap=T + .001, self_gap=T * 2 + .001, bend=900., shear=6e3, rub=1., h=.008, pad=(.05, .05, .06), damp=5., stuffing=300.)
    S.log(name, S.through(W[::4], F, sol)); W, Q, R = S.thicken(W, F, u, v, sh, T, puff=.2, seed=seed, soft=2); S.save(name, W, Q, R); import rest; rest.apply(S.SC, [o.name for o in S.SC.objects if o.name != name])


def towels(S):
    from plan import PX1, D
    x0, y0, y1 = PX1 + .02, 6.06, D - .008; T = sorted(o.name for o in S.SC.objects if o.name.startswith("TowelShelf.Towel")); left = list(T); R = ["TowelShelf.Rolled%d" % k for k in range(3)]; i = 0
    for z, n in ((.58, 3), (1.02, 2), (1.46, 1)):
        for k in range(n): nm = T[i]; left.remove(nm); z = folded(S, nm, x0 + .05, x0 + .39, y0 + .015, y1 - .02, z + .002, seed=i + 1, others=left + R); i += 1
    for k in range(3): rolled(S, R[k], x0 + .13 + k * .140, y0 + .055, y1 - .05, .283, k + 1, R[k + 1:] + T)


def tote(S, nu=22, nv=26):
    m = root(S, "Hooks"); w, l = .30, .36; I = np.zeros((2, nu + 1, nv + 1), int); P = []; X = []
    for s in (0, 1):
        for i in range(nu + 1):
            for j in range(nv + 1):
                if s and (i in (0, nu) or j in (0, nv)): I[1, i, j] = I[0, i, j]; continue
                a, b = i / nu * 2 - 1, j / nv; e = (1 - a ** 4) * (1 - (2 * b - 1) ** 4); g = 1 if s == 0 else -1; I[s, i, j] = len(P); P.append((.18 + a * w / 2 * (1 - .06 * e), -.062 - g * (.004 + .022 * e * (.5 + b)), -.255 - b * l)); X.append((a * w / 2, b * l, 0 if e == 0 else g * .004))
    F = []
    for s in (0, 1):
        for i in range(nu):
            for j in range(nv): q = (I[s, i, j], I[s, i + 1, j], I[s, i + 1, j + 1], I[s, i, j + 1]); F.append(q[::-1] if s == 0 else q)
    V = put(m, P); X = np.array(X); F = np.array(F); vol = np.einsum("ij,ij->i", V[F[:, 0]] - V.mean(0), np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])).sum() / 6; print("tote volume", vol)
    if vol < 0: F = F[:, ::-1]; vol = -vol
    pin = np.zeros(len(V)); top = np.array([p[2] > -.2551 for p in P]); xs = np.array(P)[:, 0]
    for x in (.11, .25): pin[np.nonzero(top)[0][np.argsort(np.abs(xs[top] - x))[:2]]] = 1
    sol = S.near(["Hooks.Tote", "Hooks.ToteStrap"], V, .1); lo = V[:, 2].min(); load = lambda Q: np.stack([0 * Q[:, 0], 0 * Q[:, 0], -25. * np.clip((lo + .14 - Q[:, 2]) / .14, 0, 1)], 1)
    W = S.drop(V, F, sol, R=X, pin=pin, log=S.log, seconds=1.8, gap=.003, self_gap=.004, bend=120., shear=2.5e3, pressure=4., fill=vol, h=.006, pad=(.06, .06, .12), damp=3., load=load); S.log("tote", S.through(W[::3], F, sol)); S.save("Hooks.Tote", W, F, X)


def pouf(S):
    o = S.SC.objects["Pouf.Pouf"]; V, F = S.world(o); V = V + [0, 0, .01]; sol = S.near(["Pouf.Pouf"], V); a = V.mean(0); vol = sum(np.dot(V[f[0]] - a, np.cross(V[f[k]] - a, V[f[k + 1]] - a)) for f in F for k in range(1, len(f) - 1)) / 6; print("pouf volume", vol, set(map(len, F)))
    W = S.drop(V, F, sol, log=S.log, seconds=1.6, gap=.002, bend=900., shear=6e3, pressure=4., fill=vol, stuffing=420., rub=2., damp=4.); Q = S.smooth_field(W, [tuple(f) if len(f) == 4 else tuple(f) + (f[-1],) for f in F], 2); pole = np.linalg.norm(V[:, :2] - V[:, :2].mean(0), axis=1) < .01; Q[pole] = W[pole]; W = Q; W[:, 2] = np.maximum(W[:, 2], .0155); S.log("pouf", S.through(W[::3], F, sol)); S.save("Pouf.Pouf", W, [list(f) + [-1] * (4 - len(f)) for f in F], np.zeros((0, 3)))


JOBS = {"bed.pillows": (("Bed.PillowL", "Bed.PillowR", "Bed.PillowCharcoal", "Bed.PillowGold", "Bed.Duvet", "Bed.Throw"), bed_pillows), "bed.cushions": (("Bed.PillowCharcoal", "Bed.PillowGold", "Bed.Throw"), bed_cushions),
        "bed.duvet": (("Bed.Duvet", "Bed.Throw", "Bed.PillowCharcoal", "Bed.PillowGold"), bed_duvet), "bed.throw": (("Bed.Throw",), bed_throw),
        "sofa": (("Sofa.PillowGold", "Sofa.PillowGreen"), sofa), "bench": (("Bench.Throw",), bench), "dish": ((), dish), "hand": ((), hand), "curtain": ((), curtain), "towels": ((), towels), "tote": ((), tote), "pouf": (("Pouf.Pouf",), pouf)}
