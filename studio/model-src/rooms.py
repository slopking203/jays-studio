"""The apartment itself: walls, floors, ceilings, doors and windows, and everything the kitchen, bathroom and entry hold.
   Real sizes, in metres, from plan.py.  x: TV wall to bedroom.  y: front windows to back wall.  z: up."""
import math
import random

import bpy
from mathutils import Vector, noise

from lib import *  # noqa: F401,F403
from lib import box, cyl, sphere, lathe, torus, quad, tube, soft_box, pillow, drape, piece, sub, add_obj, mesh_from, smooth, pick, books_stack
from plan import W, D, H, EXT, PX0, PX1, BY0, BY1, CX0, CX1, WINDOWS
from furniture import pot, pothos, succulent, mug, point_light, no_shadow, R

PI = math.pi
DOOR_H, SILL, HEAD, TRIM, BASE_H = 2.032, 0.85, 2.35, 0.055, 0.09
BED_DOOR, BATH_DOOR, FRONT_DOOR, CLOSET_DOOR = (2.55, 3.464), (4.80, 5.664), (4.45, 5.364), (8.52, 9.28)


def cells(u0, u1, z0, z1, holes):
    """A wall rectangle with openings, as plain rectangles."""
    us = sorted({u0, u1, *[c for h in holes for c in h[:2] if u0 < c < u1]})
    for a, b in zip(us, us[1:]):
        m, z = (a + b) / 2, z0
        for h in sorted((h for h in holes if h[0] < m < h[1]), key=lambda h: h[2]):
            if h[2] > z:
                yield a, b, z, h[2]
            z = h[3]
        if z < z1:
            yield a, b, z, z1


def face(p, name, wall, at, u0, u1, z0, z1, mat):
    """One flat piece of wall seen from the room. wall: the way it faces."""
    v = {"+x": [(at, u1, z0), (at, u0, z0), (at, u0, z1), (at, u1, z1)][::-1], "-x": [(at, u0, z0), (at, u1, z0), (at, u1, z1), (at, u0, z1)][::-1],
         "+y": [(u0, at, z0), (u1, at, z0), (u1, at, z1), (u0, at, z1)][::-1], "-y": [(u0, at, z0), (u1, at, z0), (u1, at, z1), (u0, at, z1)],
         "+z": [(u0, z0, at), (u1, z0, at), (u1, z1, at), (u0, z1, at)], "-z": [(u0, z0, at), (u1, z0, at), (u1, z1, at), (u0, z1, at)][::-1]}[wall]
    me = mesh_from(name, v, [(0, 1, 2, 3)])
    n = Vector({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[wall[1]]) * (1 if wall[0] == "+" else -1)
    if me.polygons[0].normal.dot(n) < 0:
        me.flip_normals()
    me.materials.append(mat)
    return add_obj(p, name, me)


def shell(M):
    """Room by room. Pieces are named Living, Bedroom, Bath so each room can be baked and loaded by itself."""
    LV, BD, BT, K = piece("LivingShell"), piece("BedroomShell"), piece("BathShell"), piece("Block")
    fronts = [(a, b, SILL, HEAD) for a, b in WINDOWS]
    dv = lambda d: (d[0], d[1], 0, DOOR_H)
    # floors and ceilings
    face(piece("LivingFloor"), "Floor", "+z", 0, 0, PX0, 0, D, M.floor)
    face(piece("BedroomFloor"), "Floor", "+z", 0, PX1, W, 0, BY0, M.floor)
    face(piece("BathFloor"), "Floor", "+z", 0, PX1, CX0, BY1, D, M.tile_floor)
    for p, r in ((LV, (0, PX0, 0, D)), (BD, (PX1, W, 0, BY0)), (BT, (PX1, CX0, BY1, D))):
        face(p, "Ceiling", "-z", H, *r, M.ceiling)
    def run(p, name, wall, at, u0, u1, mat, holes=(), base=True):
        for i, (a, b, z0, z1) in enumerate(cells(u0, u1, 0, H, list(holes))):
            face(p, "%s%d" % (name, i), wall, at, a, b, z0, z1, mat)
        if base:
            doors = [h for h in holes if h[2] == 0]
            for i, (a, b, *_r) in enumerate(cells(u0, u1, 0, BASE_H, [(h[0] - TRIM, h[1] + TRIM, 0, BASE_H) for h in doors])):
                t = 0.014
                lo, hi = {"+x": ((at, a, 0), (at + t, b, BASE_H)), "-x": ((at - t, a, 0), (at, b, BASE_H)), "+y": ((a, at, 0), (b, at + t, BASE_H)),
                          "-y": ((a, at - t, 0), (b, at, BASE_H))}[wall]
                box(p, "Base%s%d" % (name, i), lo, hi, M.base, bevel=0.003)
    run(LV, "TVWall", "+x", 0, 0, D, M.charcoal_wall)
    run(LV, "Front", "+y", 0, 0, PX0, M.white_wall, fronts[:2])
    run(LV, "Back", "-y", D, 0, PX0, M.white_wall, [dv(FRONT_DOOR)])
    a, b = BED_DOOR[1] + TRIM, BATH_DOOR[0] - TRIM                      # between the two doors: the green wall with the arcade
    run(LV, "PartA", "-x", PX0, 0, a, M.white_wall, [dv(BED_DOOR)])
    run(LV, "PartGreen", "-x", PX0, a, b, M.green_wall)
    run(LV, "PartB", "-x", PX0, b, D, M.white_wall, [dv(BATH_DOOR)])
    run(BD, "Head", "-x", W, 0, BY0, M.green_wall)
    run(BD, "Front", "+y", 0, PX1, W, M.white_wall, fronts[2:])
    run(BD, "Side", "+x", PX1, 0, BY0, M.white_wall, [dv(BED_DOOR)])
    run(BD, "Closet", "-y", BY0, PX1, W, M.white_wall, [dv(CLOSET_DOOR)])
    run(BT, "Side", "+x", PX1, BY1, D, M.white_wall, [dv(BATH_DOOR)])
    run(BT, "Vanity", "+y", BY1, PX1, CX0, M.white_wall)
    run(BT, "Back", "-y", D, PX1, CX0, M.white_wall)
    run(BT, "End", "-x", CX0, BY1, D, M.white_wall)
    # what stops the light: solid cores just behind the faces, never drawn
    e, far = 0.012, 0.4
    def core(n, lo, hi):
        box(K, n, lo, hi, M.shell, bevel=0)
    for i, (u0, u1, z0, z1) in enumerate(cells(-far, W + far, -0.3, H + 0.3, [(a_ - .0, b_ + .0, SILL, HEAD) for a_, b_ in WINDOWS])):
        core("F%d" % i, (u0, -EXT, z0), (u1, -e, z1))
    core("L", (-far, -EXT, -.3), (-e, D + far, H + .3)); core("R", (W + e, -EXT, -.3), (W + far, D + far, H + .3)); core("B", (-far, D + e, -.3), (W + far, D + far, H + .3))
    core("Top", (-far, -EXT, H + e), (W + far, D + far, H + .3)); core("Bot", (-far, -EXT, -.3), (W + far, D + far, -e))
    for i, (u0, u1, z0, z1) in enumerate(cells(0, D, 0, H, [dv(BED_DOOR), dv(BATH_DOOR)])):
        core("P%d" % i, (PX0 + e, u0, z0), (PX1 - e, u1, z1))
    core("BB", (PX1, BY0 + e, 0), (W, BY1 - e, H)); core("CC", (CX0 + e, BY1, 0), (CX1 - e, D, H)); core("FD", (FRONT_DOOR[0], D + .004, 0), (FRONT_DOOR[1], D + .1, DOOR_H))
    # through-the-wall door linings and trims on both sides
    for nm, (a, b), rooms in (("Bed", BED_DOOR, (LV, BD)), ("Bath", BATH_DOOR, (LV, BT))):
        box(LV, nm + "JambA", (PX0 - .012, a - .02, 0), (PX1 + .012, a, DOOR_H), M.trim, bevel=.002)
        box(LV, nm + "JambB", (PX0 - .012, b, 0), (PX1 + .012, b + .02, DOOR_H), M.trim, bevel=.002)
        box(LV, nm + "JambT", (PX0 - .012, a - .02, DOOR_H), (PX1 + .012, b + .02, DOOR_H + .02), M.trim, bevel=.002)
        box(LV, nm + "Sill", (PX0 - .004, a, 0), (PX1 + .004, b, .006), M.walnut, bevel=.002)
        for p, x0, x1 in ((rooms[0], PX0 - .016, PX0), (rooms[1], PX1, PX1 + .016)):
            box(p, nm + "TrimA", (x0, a - TRIM, 0), (x1, a - .018, DOOR_H + TRIM), M.trim, bevel=.003)
            box(p, nm + "TrimB", (x0, b + .018, 0), (x1, b + TRIM, DOOR_H + TRIM), M.trim, bevel=.003)
            box(p, nm + "TrimT", (x0, a - TRIM, DOOR_H + .018), (x1, b + TRIM, DOOR_H + TRIM), M.trim, bevel=.003)
    for p, nm, (a, b), y in ((LV, "Front", FRONT_DOOR, D), (BD, "Closet", CLOSET_DOOR, BY0)):
        box(p, nm + "DTrimA", (a - TRIM, y - .02, 0), (a, y, DOOR_H + TRIM), M.trim, bevel=.003); box(p, nm + "DTrimB", (b, y - .02, 0), (b + TRIM, y, DOOR_H + TRIM), M.trim, bevel=.003)
        box(p, nm + "DTrimT", (a - TRIM, y - .02, DOOR_H), (b + TRIM, y, DOOR_H + TRIM), M.trim, bevel=.003)


def leaf(p, name, w, M, knob=1, peep=False):
    """A door seen from both sides: hinge at the local origin, leaf along +x, 44 mm thick."""
    h, t = DOOR_H - .012, .040
    box(p, name, (.004, 0, .008), (w - .004, t, h), M.door, bevel=.003)
    for s, y in ((-1, 0), (1, t)):                                      # two sunk-looking panels each side
        for z0, z1 in ((.22, .92), (1.06, h - .17)):
            for nm, lo, hi in (("a", (.13, z0), (w - .13, z0 + .03)), ("b", (.13, z1 - .03), (w - .13, z1)), ("c", (.13, z0 + .03), (.16, z1 - .03)), ("d", (w - .16, z0 + .03), (w - .13, z1 - .03))):
                box(p, "%sPanel" % name, (lo[0], min(y, y + s * .007), lo[1]), (hi[0], max(y, y + s * .007), hi[1]), M.door, bevel=.003)
        xk = w - .065
        cyl(p, "KnobRose", (xk, y, .97), (xk, y + s * .008, .97), .028, M.brass); cyl(p, "KnobStem", (xk, y, .97), (xk, y + s * .045, .97), .009, M.brass)
        sphere(p, "Knob", (xk, y + s * .055, .97), .026, M.brass, scale=(1, .75, 1), seg=20, rings=12)
    for z in (.25, 1.0, 1.78):
        cyl(p, "Hinge", (.0, t / 2, z), (.0, t / 2, z + .09), .008, M.brass, seg=10)
    if peep:
        cyl(p, "Peep", (w / 2, -.004, 1.5), (w / 2, 0, 1.5), .009, M.brass); cyl(p, "Bolt", (w - .065, 0, 1.12), (w - .065, -.012, 1.12), .028, M.brass)
        box(p, "BoltTurn", (w - .070, -.03, 1.10), (w - .060, -.012, 1.14), M.brass, bevel=.002)


def doors(M):
    leaf(piece("LivingDoor", (FRONT_DOOR[0], D - .030, 0)), "Leaf", FRONT_DOOR[1] - FRONT_DOOR[0], M, peep=True)
    leaf(piece("BedroomDoor", (PX1 + .02, BED_DOOR[1] - .002, 0), rz=R(-3)), "Leaf", BED_DOOR[1] - BED_DOOR[0] - .01, M)
    leaf(piece("BathDoor", (PX1 + .02, BATH_DOOR[1] - .002, 0), rz=R(-2)), "Leaf", BATH_DOOR[1] - BATH_DOOR[0] - .01, M)
    leaf(piece("BedroomCloset", (CLOSET_DOOR[0], BY0 - .026, 0)), "Leaf", CLOSET_DOOR[1] - CLOSET_DOOR[0], M)


def windows(M):
    for i, (a0, a1) in enumerate(WINDOWS):
        p = piece("LivingWin%d" % i if i < 2 else "BedroomWin%d" % i)
        t, d, z0, z1 = .05, .06, SILL, HEAD
        def bx(nm, u0, u1, w0, w1, dep=d):
            box(p, nm, (u0, 0, w0), (u1, dep, w1), M.powder, bevel=.004)
        bx("L", a0 - t, a0, z0 - t, z1 + t); bx("R", a1, a1 + t, z0 - t, z1 + t); bx("T", a0, a1, z1, z1 + t); bx("Sill", a0 - .06, a1 + .06, z0 - t, z0, .12)
        mid = (a0 + a1) / 2; bx("M", mid - .018, mid + .018, z0, z1, .045); zc = z0 + (z1 - z0) * .62; bx("H", a0, a1, zc - .015, zc + .015, .045)
        no_shadow(quad(piece("Window"), "Pane%d" % i, a1 - a0, z1 - z0, M.pane, (mid, .012, (z0 + z1) / 2), rot=(0, 0, PI)))


# ----------------------------------------------------------------------------- shapes the furniture didn't need
def loft(p, name, rings, mat, seg=40, cap=(True, True), loc=(0, 0, 0), sharp=50):
    """Skin over stacked rounded outlines: (cx, cy, half width, half depth, z, squareness)."""
    v, f = [], []
    for (cx, cy, rx, ry, z, P) in rings:
        for k in range(seg):
            a = 2 * PI * (k + .5) / seg; c, s = math.cos(a), math.sin(a); q = (abs(c) ** P + abs(s) ** P) ** (-1 / P); v.append((cx + rx * c * q, cy + ry * s * q, z))
    for i in range(len(rings) - 1):
        for k in range(seg):
            f.append((i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k))
    if cap[0]: f.append(tuple(range(seg))[::-1])
    if cap[1]: f.append(tuple((len(rings) - 1) * seg + k for k in range(seg)))
    me = mesh_from(name, v, f); o = add_obj(p, name, me, loc=loc); me.materials.append(pick(mat)); smooth(me, sharp); return o


def basin(p, name, x0, y0, x1, y1, z, depth, mat, wall=.03, P=4, seg=48, r=1.0):
    """A sunk bowl with its flat rim reaching out to the rectangle x0..x1, y0..y1."""
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2; g, h = a - wall, b - wall
    return loft(p, name, [(cx, cy, a, b, z, 60), (cx, cy, g, h, z, P), (cx, cy, g - .008, h - .008, z - .008, P), (cx, cy, g * .93, h * .90, z - depth * .75, P),
                          (cx, cy, g * .86, h * .80, z - depth * .96, P), (cx, cy, g * .5, h * .45, z - depth, P)], mat, seg=seg, cap=(False, True), sharp=60)


def cloth_wave(p, name, x0, x1, y, z0, z1, waves, amp, mat, seed=0, along="x"):
    """Hanging cloth gathered into folds."""
    n, m = waves * 10, 14; rnd = random.Random(seed); ph = [rnd.uniform(-.5, .5) for _ in range(waves + 2)]; v, f = [], []
    for j in range(m + 1):
        t = j / m
        for i in range(n + 1):
            u = i / n; k = u * waves; a = 2 * PI * k + ph[int(k)] * (1 - abs(2 * (k % 1) - 1)); g = amp * (.55 + .6 * t) * (1 + .3 * ph[int(k)])
            x = x0 + (x1 - x0) * (u + .012 * t * math.sin(5 * u + seed)); w = y + g * math.sin(a) + .012 * noise.noise(Vector((u * 5, t * 2, seed))); z = z1 + (z0 - z1) * t + .006 * math.sin(a) * t
            v.append((x, w, z) if along == "x" else (w, x, z))
    for j in range(m):
        for i in range(n):
            a = j * (n + 1) + i; f.append((a, a + n + 1, a + n + 2, a + 1))
    me = mesh_from(name, v, f); o = add_obj(p, name, me); me.materials.append(pick(mat)); smooth(me); s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = .003; return o


def towel(p, name, lo, hi, mat, seed):
    soft_box(p, name, lo, hi, mat, P=5, crown=.004, lump=.005, seed=seed, cuts=6, lump_freq=9)


# ----------------------------------------------------------------------------- kitchen
def kitchen(M):
    yb, yf, zt = D - .004, D - .635, .915
    p = piece("Cabinets")
    def pull(x0, x1, z, y=None, up=False):
        y = yf + .004 if y is None else y
        if up:
            cyl(p, "Pull", (x0, y - .028, z), (x0, y - .028, x1), .005, M.brass, seg=10)
            for zz in (z + .02, x1 - .02): cyl(p, "PullPost", (x0, y - .028, zz), (x0, y + .006, zz), .004, M.brass, seg=8)
        else:
            cyl(p, "Pull", (x0, y - .028, z), (x1, y - .028, z), .005, M.brass, seg=10)
            for xx in (x0 + .02, x1 - .02): cyl(p, "PullPost", (xx, y - .028, z), (xx, y + .006, z), .004, M.brass, seg=8)
    def front(x0, x1, z0, z1, y=None, mat=None):
        y = yf + .010 if y is None else y; box(p, "Front", (x0 + .002, y, z0 + .002), (x1 - .002, y + .019, z1 - .002), mat or M.cabinet, bevel=.002)
    for x0, x1 in ((.945, 2.0), (3.372, 4.04)):
        box(p, "Toe", (x0, yf + .09, 0), (x1, yf + .10, .105), M.powder, bevel=0); box(p, "Carcass", (x0, yf + .030, .10), (x1 if x0 < 3 else x1 - .018, yb, zt - (.036 if x0 < 3 else .235)), M.cabinet, bevel=.001)
    box(p, "EndPanel", (4.022, yf + .010, 0), (4.04, yb, zt - .036), M.cabinet, bevel=.002)
    for i, (z0, z1) in enumerate(((.11, .40), (.40, .68), (.68, .872))): front(.945, 1.405, z0, z1); pull(1.075, 1.275, z1 - .05)
    front(1.405, 2.0, .68, .872); pull(1.60, 1.80, .822); front(1.405, 1.7025, .11, .68); front(1.7025, 2.0, .11, .68); pull(1.665, .62, .46, up=True); pull(1.740, .62, .46, up=True)
    front(3.372, 3.697, .11, .872); front(3.697, 4.022, .11, .872); pull(3.66, .82, .66, up=True); pull(3.734, .82, .66, up=True)
    # counters: solid left of the range, cut round the sink on the right
    c = piece("Counter"); sx0, sx1, sy0, sy1 = 3.43, 3.98, yf + .075, yf + .075 + .43
    box(c, "Left", (.935, yf - .012, zt - .036), (2.0, yb, zt), M.quartz, bevel=.004, seg=2)
    box(c, "RightA", (2.762, yf - .012, zt - .036), (sx0, yb, zt), M.quartz, bevel=.004); box(c, "RightB", (sx1, yf - .012, zt - .036), (4.055, yb, zt), M.quartz, bevel=.004)
    box(c, "RightC", (sx0, yf - .012, zt - .036), (sx1, sy0, zt), M.quartz, bevel=0); box(c, "RightD", (sx0, sy1, zt - .036), (sx1, yb, zt), M.quartz, bevel=0)
    s = piece("Sink"); basin(s, "Bowl", sx0 - .004, sy0 - .004, sx1 + .004, sy1 + .004, zt - .010, .21, M.steel, wall=.006, P=9)
    cyl(s, "Drain", ((sx0 + sx1) / 2, (sy0 + sy1) / 2, zt - .219), ((sx0 + sx1) / 2, (sy0 + sy1) / 2, zt - .214), .043, M.steel_dark)
    fx, fy = (sx0 + sx1) / 2, sy1 + .045
    cyl(s, "TapBase", (fx, fy, zt), (fx, fy, zt + .035), .024, M.brass); tube(s, "Tap", [(fx, fy, zt + .03), (fx, fy, zt + .30), (fx, fy - .06, zt + .39), (fx, fy - .17, zt + .37), (fx, fy - .20, zt + .26)], .011, M.brass)
    cyl(s, "TapHandle", (fx + .024, fy, zt + .05), (fx + .085, fy, zt + .075), .006, M.brass); cyl(s, "TapHead", (fx, fy - .20, zt + .20), (fx, fy - .20, zt + .27), .015, M.brass)
    # tiled splash, wall cupboards
    t = piece("Splash"); face(t, "TileA", "-y", D - .008, .935, 4.055, zt, 1.38, M.tile_green); face(t, "TileB", "-y", D - .008, 2.0, 2.762, 1.38, 1.62, M.tile_green)
    box(t, "TileEnd", (4.055, D - .009, zt), (4.060, D, 1.38), M.brass, bevel=0)
    u = piece("Uppers"); z0, z1, yd = 1.38, 2.14, D - .33
    for k, (x0, x1, za, y) in enumerate(((.945, 1.4725, z0, yd), (1.4725, 2.0, z0, yd), (2.762, 3.188, z0, yd), (3.188, 3.614, z0, yd), (3.614, 4.04, z0, yd), (2.0, 2.762, 1.86, yd), (.02, .4825, 1.84, D - .60), (.4825, .945, 1.84, D - .60))):
        box(u, "Body%d" % k, (x0, y + .021, za), (x1, D - .003, z1), M.walnut, bevel=.001); box(u, "Door%d" % k, (x0 + .002, y, za), (x1 - .002, y + .019, z1 - .002), M.walnut, bevel=.002)
        xk = x1 - .035 if k in (0, 2, 4, 6) else x0 + .035
        if k != 5: cyl(u, "Knob%d" % k, (xk, y, za + .06), (xk, y - .022, za + .06), .008, M.brass, seg=12)
    box(u, "Light", (.98, D - .29, z0 - .010), (1.97, D - .27, z0), M.strip, bevel=0); box(u, "LightB", (2.80, D - .29, z0 - .010), (4.0, D - .27, z0), M.strip, bevel=0)
    # hood
    loft(u, "Hood", [(2.381, D - .245, .378, .243, 1.62, 40), (2.381, D - .245, .378, .243, 1.665, 40), (2.381, D - .165, .20, .163, 1.86, 40)], M.steel, seg=48, sharp=25)
    box(u, "HoodRim", (2.002, D - .492, 1.618), (2.760, D - .486, 1.668), M.brass, bevel=.001)
    # range, 30 in
    r = piece("Range"); x0, x1 = 2.004, 2.758
    box(r, "Body", (x0, yf + .02, .03), (x1, yb - .01, zt - .004), M.steel_dark, bevel=.003); box(r, "Drawer", (x0 + .004, yf - .004, .06), (x1 - .004, yf + .02, .215), M.steel, bevel=.004)
    box(r, "OvenDoor", (x0 + .004, yf - .014, .225), (x1 - .004, yf + .02, .755), M.steel, bevel=.005); box(r, "OvenGlass", (x0 + .10, yf - .017, .33), (x1 - .10, yf - .013, .64), M.gloss, bevel=.002)
    cyl(r, "OvenBar", (x0 + .05, yf - .058, .705), (x1 - .05, yf - .058, .705), .010, M.steel, seg=14)
    for xx in (x0 + .07, x1 - .07): cyl(r, "OvenBarPost", (xx, yf - .058, .705), (xx, yf - .012, .705), .008, M.steel, seg=10)
    box(r, "Panel", (x0, yf - .012, .765), (x1, yf + .04, zt - .004), M.steel, bevel=.006)
    for i in range(5):
        xx = x0 + .10 + i * (x1 - x0 - .20) / 4; cyl(r, "Dial%d" % i, (xx, yf - .012, .835), (xx, yf - .040, .835), .021, M.gloss, r2=.018, seg=20); box(r, "DialMark%d" % i, (xx - .0015, yf - .042, .838), (xx + .0015, yf - .039, .855), M.gold_paint, bevel=0)
    box(r, "Top", (x0, yf - .008, zt - .004), (x1, yb - .01, zt + .006), M.gloss, bevel=.003); box(r, "Guard", (x0, yb - .045, zt), (x1, yb - .008, zt + .055), M.steel, bevel=.004)
    for i, (gx, gy, gr) in enumerate(((x0 + .19, yf + .17, .048), (x1 - .19, yf + .17, .040), (x0 + .19, yf + .43, .036), (x1 - .19, yf + .43, .048))):
        cyl(r, "Burner%d" % i, (gx, gy, zt + .006), (gx, gy, zt + .018), gr, M.iron, r2=gr * .85, seg=24)
        for a in (0, 1):
            for q in (-1, 1):
                d = .085 * q; lo, hi = ((gx - .15, gy + d - .005, zt + .022), (gx + .15, gy + d + .005, zt + .034)) if a else ((gx + d - .005, gy - .12, zt + .022), (gx + d + .005, gy + .12, zt + .034)); box(r, "Grate", lo, hi, M.iron, bevel=.002)
        for q in (-1, 1):
            for w in (-1, 1): box(r, "GrateLeg", (gx + .085 * q - .005, gy + .085 * w - .005, zt + .006), (gx + .085 * q + .005, gy + .085 * w + .005, zt + .024), M.iron, bevel=0)
    # dishwasher, 24 in
    w = piece("Dishwasher"); box(w, "Body", (2.766, yf + .02, .10), (3.368, yb, zt - .04), M.steel_dark, bevel=0); box(w, "Door", (2.766, yf - .004, .115), (3.368, yf + .02, zt - .042), M.steel, bevel=.004)
    box(w, "Toe", (2.766, yf + .09, 0), (3.368, yf + .10, .11), M.powder, bevel=0); cyl(w, "Bar", (2.82, yf - .046, .79), (3.314, yf - .046, .79), .009, M.steel, seg=14)
    for xx in (2.84, 3.294): cyl(w, "BarPost", (xx, yf - .046, .79), (xx, yf - .002, .79), .007, M.steel, seg=10)
    # fridge, 36 in, counter depth
    g = piece("Fridge"); x0, x1, y0, zt2 = .022, .928, D - .72, 1.78
    box(g, "Body", (x0, y0 + .065, .03), (x1, yb, zt2), M.steel_dark, bevel=.004); xm = (x0 + x1) / 2
    for nm, a, b, za, zb in (("DoorL", x0, xm - .003, .72, zt2), ("DoorR", xm + .003, x1, .72, zt2), ("DrawerA", x0, x1, .39, .712), ("DrawerB", x0, x1, .055, .382)):
        box(g, nm, (a, y0, za), (b, y0 + .06, zb), M.steel, bevel=.009, seg=3)
    for xx in (xm - .045, xm + .045):
        cyl(g, "Bar", (xx, y0 - .045, .86), (xx, y0 - .045, 1.52), .010, M.steel, seg=14)
        for zz in (.90, 1.48): cyl(g, "BarPost", (xx, y0 - .045, zz), (xx, y0 + .002, zz), .008, M.steel, seg=10)
    for zz in (.655, .325):
        cyl(g, "Bar", (x0 + .12, y0 - .045, zz), (x1 - .12, y0 - .045, zz), .010, M.steel, seg=14)
        for xx in (x0 + .16, x1 - .16): cyl(g, "BarPost", (xx, y0 - .045, zz), (xx, y0 + .002, zz), .008, M.steel, seg=10)
    for i, (xx, zz, ww, hh, m, a) in enumerate(((.18, 1.42, .10, .14, M.art[0], 4), (.33, 1.36, .075, .075, M.paper, -6), (.20, 1.24, .09, .06, M.paper, 3))):
        quad(g, "Note%d" % i, ww, hh, m, (xx, y0 - .0015, zz), rot=(0, R(a), 0)); cyl(g, "Magnet%d" % i, (xx, y0 - .001, zz + hh / 2 - .012), (xx, y0 - .007, zz + hh / 2 - .012), .010, (M.gold_paint, M.green_paint, M.plastic)[i], seg=16)
    # island with two stools and two lamps over it
    i_ = piece("Island"); ix0, ix1, iy0, iy1 = 1.35, 2.87, 4.085, 4.695
    box(i_, "Toe", (ix0 + .06, iy0 + .33, 0), (ix1 - .06, iy1 - .07, .10), M.powder, bevel=0); box(i_, "Body", (ix0 + .04, iy0 + .29, .10), (ix1 - .04, iy1 - .035, zt - .04), M.walnut, bevel=.004)
    box(i_, "Top", (ix0, iy0, zt - .04), (ix1, iy1, zt), M.quartz, bevel=.005, seg=3)
    for x0 in (ix0 + .03, ix1 - .06): box(i_, "Side", (x0, iy0 + .03, 0), (x0 + .03, iy1 - .035, zt - .04), M.walnut, bevel=.003)
    for k in range(3):
        a = ix0 + .066 + k * .4653; box(i_, "Front%d" % k, (a, iy1 - .035, .11), (a + .461, iy1 - .016, .868), M.cabinet, bevel=.002)
        cyl(i_, "Pull%d" % k, (a + .13, iy1 + .012, .80), (a + .33, iy1 + .012, .80), .005, M.brass, seg=10)
        for q in (.15, .31): cyl(i_, "PullPost", (a + q, iy1 + .012, .80), (a + q, iy1 - .018, .80), .004, M.brass, seg=8)
    for n_, (sx, m) in enumerate(((1.75, M.gold_velvet), (2.47, M.green_velvet))):
        q = piece("Stool%d" % n_, (sx, 4.105 if n_ == 0 else 4.07, 0), rz=R(8 if n_ == 0 else -14))
        loft(q, "Seat", [(0, 0, .150, .150, .612, 2), (0, 0, .182, .182, .618, 2), (0, 0, .190, .190, .640, 2), (0, 0, .182, .182, .662, 2), (0, 0, .130, .130, .672, 2), (0, 0, .03, .03, .670, 2)], m, seg=36)
        cyl(q, "Pan", (0, 0, .597), (0, 0, .613), .165, M.powder, seg=32)
        for k in range(4):
            a = PI / 4 + k * PI / 2; cyl(q, "Leg%d" % k, (.21 * math.cos(a), .21 * math.sin(a), 0), (.125 * math.cos(a), .125 * math.sin(a), .60), .0095, M.powder, r2=.011, seg=12); cyl(q, "Foot%d" % k, (.21 * math.cos(a), .21 * math.sin(a), 0), (.2065 * math.cos(a), .2065 * math.sin(a), .02), .012, M.brass, seg=12)
        torus(q, "Ring", .180, .007, M.brass, loc=(0, 0, .21), rot=(PI / 2, 0, 0), seg=40, tube=8)
    for n_, sx in enumerate((1.75, 2.47)):
        q = piece("Pendant%d" % n_, (sx, 4.40, 0)); lathe(q, "Shade", [(.150, 1.70), (.146, 1.735), (.125, 1.785), (.085, 1.825), (.035, 1.848), (.012, 1.860)], M.brass if n_ == 0 else M.brass, solid=.003)
        cyl(q, "Cord", (0, 0, 1.86), (0, 0, H - .02), .0025, M.plastic, seg=8); cyl(q, "Rose", (0, 0, H - .024), (0, 0, H - .001), .055, M.brass, seg=28); no_shadow(sphere(q, "Bulb", (0, 0, 1.755), .035, M.bulb, seg=16, rings=10)); point_light(q, "Glow", (0, 0, 1.735), 26, radius=.04)
    # things people leave out
    k = piece("KitchenThings")
    kx, ky = 2.004 + .19, yf + .43
    lathe(k, "Kettle", [(.001, .036), (.085, .036), (.095, .046), (.092, .09), (.072, .135), (.045, .155), (.001, .158)], M.green_paint, loc=(kx, ky, zt)); sphere(k, "KettleKnob", (kx, ky, zt + .168), .012, M.brass, seg=16, rings=10)
    tube(k, "KettleHandle", [(kx - .065, ky, zt + .14), (kx - .055, ky, zt + .215), (kx + .055, ky, zt + .215), (kx + .065, ky, zt + .14)], .006, M.plastic); cyl(k, "KettleSpout", (kx + .070, ky, zt + .085), (kx + .128, ky, zt + .135), .014, M.green_paint, r2=.008, seg=14)
    brd = sub(k, "Board", (1.18, D - .012, zt), (R(9), 0, 0)); box(brd, "Wood", (-.12, -.034, 0), (.12, -.014, .36), M.walnut, bevel=.006); brd2 = sub(k, "BoardB", (1.31, D - .035, zt), (R(11), 0, R(0))); box(brd2, "Wood", (-.09, -.036, 0), (.09, -.018, .26), M.oak_plain, bevel=.006)
    pot(k, "Crock", (1.80, D - .13, zt), .052, .056, .15, M.ceramic_cream, M.soil, wall=.006)
    rnd = random.Random(3)
    for n_ in range(5):
        a = rnd.uniform(0, 6.28); dx, dy = .028 * math.cos(a), .028 * math.sin(a); cyl(k, "Utensil%d" % n_, (1.80 + dx * .4, D - .13 + dy * .4, zt + .03), (1.80 + dx * 1.9, D - .13 + dy * 1.7, zt + .27 + .02 * n_), .005, (M.oak_plain, M.walnut["z"], M.steel)[n_ % 3], seg=8)
        sphere(k, "UtensilHead%d" % n_, (1.80 + dx * 1.95, D - .13 + dy * 1.75, zt + .285 + .02 * n_), .024, (M.oak_plain, M.walnut["z"], M.steel)[n_ % 3], scale=(1, .35, 1.4), seg=14, rings=8)
    box(k, "Coffee", (1.46, D - .30, zt), (1.63, D - .06, zt + .03), M.plastic, bevel=.006); box(k, "CoffeeBack", (1.46, D - .15, zt + .03), (1.63, D - .06, zt + .33), M.plastic, bevel=.008, seg=3); box(k, "CoffeeTop", (1.46, D - .29, zt + .25), (1.63, D - .14, zt + .33), M.plastic, bevel=.008, seg=3)
    lathe(k, "Carafe", [(.001, 0), (.052, 0), (.060, .02), (.062, .09), (.045, .135), (.048, .15)], M.gloss, loc=(1.545, D - .22, zt + .031)); torus(k, "CarafeHandle", .035, .006, M.plastic, loc=(1.545, D - .30, zt + .10), rot=(0, 0, PI / 2), seg=20, tube=8)
    cyl(k, "RollBase", (3.12, D - .13, zt), (3.12, D - .13, zt + .012), .075, M.brass); cyl(k, "Roll", (3.12, D - .13, zt + .014), (3.12, D - .13, zt + .275), .060, M.cotton, seg=32); cyl(k, "RollPin", (3.12, D - .13, zt + .27), (3.12, D - .13, zt + .315), .006, M.brass)
    lathe(k, "Soap", [(.001, 0), (.032, 0), (.034, .01), (.034, .11), (.014, .135), (.013, .15)], M.green_paint, loc=(4.012, D - .10, zt)); cyl(k, "SoapPump", (4.012, D - .10, zt + .15), (4.012, D - .10, zt + .175), .006, M.plastic, seg=10); cyl(k, "SoapSpout", (4.012, D - .10, zt + .175), (4.012, D - .14, zt + .172), .005, M.plastic, seg=10)
    lathe(k, "FruitBowl", [(.001, .012), (.055, .0), (.06, .012), (.13, .055), (.155, .085)], M.ceramic_cream, loc=(2.30, 4.45, zt), solid=.005)
    for n_, (a, rr, zz, m) in enumerate(((.3, .062, .06, M.lemon), (1.7, .066, .06, M.apple), (2.9, .064, .062, M.lemon), (4.1, .060, .06, M.apple), (5.3, .066, .062, M.lemon), (1.0, .015, .105, M.apple), (3.6, .028, .108, M.lemon))):
        sphere(k, "Fruit%d" % n_, (2.30 + rr * math.cos(a), 4.45 + rr * math.sin(a), zt + zz), .036, m, scale=(1, 1, .93) if m is M.apple else (1.22, .95, .95), seg=20, rings=12)
    mug(k, (1.62, 4.30, zt), M.ceramic_charcoal, M.soil); books_stack(k, "Cook", (1.60, 4.54, zt), [M.books[0], M.books[3]], n=2, seed=31, w=.26, d=.20)
    drape(k, "DishTowel", [(-.030, -.30), (-.024, -.02), (.0, .012), (.024, -.02), (.028, -.24)], .34, M.linen, loc=(2.381, yf - .058, .705), rot=(0, 0, PI / 2), thick=.004, seed=12, lump=.006)
    pot(k, "HerbPot", (3.86, D - .10, zt), .042, .055, .095, M.ceramic_charcoal, M.soil); pothos(k, "Herb", (3.86, D - .10, zt + .09), M, seed=8, vines=(), n_top=14, scale=.9)


# ----------------------------------------------------------------------------- entry
def entry(M):
    p = piece("EntryMat"); box(p, "Mat", (4.50, 5.70, 0), (5.31, 6.20, .013), M.coir, bevel=.004)
    h = piece("Hooks", (PX0, 6.03, 1.68), rz=-PI / 2); box(h, "Rail", (-.26, -.020, -.045), (.26, 0, .045), M.walnut, bevel=.004)
    for i, x in enumerate((-.18, 0, .18)):
        cyl(h, "Peg%d" % i, (x, -.02, 0), (x, -.065, .012), .008, M.brass, seg=12); sphere(h, "PegEnd%d" % i, (x, -.068, .013), .014, M.brass, seg=14, rings=10)
    soft_box(h, "Tote", (.055, -.105, -.62), (.305, -.025, -.24), M.linen, P=5, crown=.012, lump=.012, seed=61, cuts=10); tube(h, "ToteStrap", [(.11, -.06, -.26), (.165, -.055, -.02), (.18, -.050, .016), (.195, -.055, -.02), (.25, -.06, -.26)], .007, M.linen)
    lathe(h, "Cap", [(.001, .068), (.05, .060), (.082, .03), (.09, 0)], M.green_velvet, loc=(-.18, -.095, -.055), rot=(R(65), 0, 0), solid=.003); soft_box(h, "CapBrim", (-.245, -.125, -.165), (-.115, -.085, -.108), M.green_velvet, P=4, crown=.002, lump=.001, seed=5, cuts=5)
    for nm, x, y, w_ in (("LivingPlateA", PX0, 2.40, "-x"), ("LivingPlateB", PX0, 5.80, "-x"), ("BedroomPlateA", PX1, 2.42, "+x"), ("BathPlateA", PX1, 4.66, "+x")):
        s = -1 if w_ == "-x" else 1; q = piece(nm); box(q, "Plate", (min(x, x + s * .006), y - .036, 1.13), (max(x, x + s * .006), y + .036, 1.25), M.plate, bevel=.002); box(q, "Switch", (min(x, x + s * .011), y - .012, 1.165), (max(x, x + s * .011), y + .012, 1.215), M.plate, bevel=.002)
    for nm, lo, hi in (("LivingOutA", (2.66, 0, .28), (2.732, .006, .40)), ("LivingOutB", (PX0 - .006, 1.55, .28), (PX0, 1.622, .40)), ("LivingOutC", (1.22, D - .015, 1.09), (1.34, D - .007, 1.162)), ("BedroomOutA", (6.60, 0, .28), (6.672, .006, .40)), ("BedroomOutB", (W - .006, 3.45, .28), (W, 3.522, .40))):
        q = piece(nm); box(q, "Plate", lo, hi, M.plate, bevel=.002)
    for nm, x, y, e_, r in (("LivingCeilA", 4.75, 5.35, 30, .15), ("LivingCeilB", 2.4, 5.35, 34, .15), ("BedroomCeil", 7.35, 2.0, 34, .19), ("BathCeil", 7.0, 5.1, 26, .15)):
        q = piece(nm, (x, y, H)); cyl(q, "Rim", (0, 0, -.028), (0, 0, 0), r + .012, M.brass, seg=40); no_shadow(cyl(q, "Glass", (0, 0, -.052), (0, 0, -.026), r, M.glow, r2=r * .8, seg=40)); point_light(q, "Glow", (0, 0, -.16), e_, color=(1.0, .86, .68), radius=.12)


# ----------------------------------------------------------------------------- bathroom
def bathroom(M):
    # tub, 60 x 30 in
    x0, x1, y0, y1, zt = 6.776, CX0 - .010, 5.638, D - .010, .505
    t = piece("Tub"); basin(t, "Bowl", x0, y0, x1, y1, zt, .37, M.enamel, wall=.075, P=5, seg=64); box(t, "Apron", (x0, y0, 0), (x1, y0 + .022, zt - .001), M.enamel, bevel=.006, seg=3); box(t, "ApronEnd", (x0, y0 + .02, 0), (x0 + .022, y1, zt - .001), M.enamel, bevel=.006, seg=3)
    cyl(t, "Drain", (x1 - .30, (y0 + y1) / 2, zt - .371), (x1 - .30, (y0 + y1) / 2, zt - .366), .032, M.brass); cyl(t, "Overflow", (x1 - .115, (y0 + y1) / 2, zt - .13), (x1 - .124, (y0 + y1) / 2, zt - .13), .036, M.brass)
    s = piece("Surround"); face(s, "Back", "-y", D - .008, x0, CX0, zt - .01, 2.15, M.tile_green); face(s, "End", "-x", CX0 - .008, y0 - .03, D, 0, 2.15, M.tile_green)
    box(s, "EdgeA", (x0 - .006, D - .010, zt - .01), (x0, D, 2.15), M.brass, bevel=0); box(s, "EdgeB", (CX0 - .010, y0 - .036, 0), (CX0, y0 - .030, 2.15), M.brass, bevel=0)
    ym = (y0 + y1) / 2; f = piece("Shower")
    cyl(f, "Spout", (CX0 - .008, ym, .64), (CX0 - .145, ym, .63), .017, M.brass); cyl(f, "SpoutTip", (CX0 - .132, ym, .635), (CX0 - .132, ym, .605), .015, M.brass); cyl(f, "ValvePlate", (CX0 - .008, ym, 1.02), (CX0 - .016, ym, 1.02), .075, M.brass, seg=36); cyl(f, "Valve", (CX0 - .016, ym, 1.02), (CX0 - .065, ym, 1.02), .020, M.brass); cyl(f, "ValveLever", (CX0 - .055, ym, 1.02), (CX0 - .058, ym - .075, 1.035), .006, M.brass)
    tube(f, "Arm", [(CX0 - .008, ym, 2.02), (CX0 - .10, ym, 2.05), (CX0 - .17, ym, 2.02)], .009, M.brass); cyl(f, "Head", (CX0 - .165, ym, 2.025), (CX0 - .20, ym, 1.985), .018, M.brass, r2=.070, seg=32); cyl(f, "HeadFace", (CX0 - .20, ym, 1.985), (CX0 - .204, ym, 1.980), .068, M.steel_dark, seg=32)
    r = 2.08; tube(f, "Rod", [(CX0 - .01, y0 + .02, r), (x0 + .10, y0 + .02, r), (x0 - .02, y0 + .05, r), (x0 - .04, y0 + .16, r), (x0 - .04, D - .01, r)], .0115, M.brass); cyl(f, "RodPlate", (CX0 - .012, y0 + .02, r), (CX0 - .001, y0 + .02, r), .030, M.brass)
    cloth_wave(f, "Curtain", 7.62, 8.24, y0 + .012, .16, 2.045, 9, .034, M.cotton, seed=4)
    for k in range(9): torus(f, "CurtainRing", .019, .0022, M.brass, loc=(7.645 + k * .0725, y0 + .02, r - .006), rot=(0, 0, PI / 2 + .1), seg=18, tube=6)
    box(f, "Niche", (7.10, D - .10, 1.13), (7.42, D - .008, 1.145), M.quartz, bevel=.002)
    for k, (dx, h, rr, m) in enumerate(((.06, .19, .030, M.ceramic_cream), (.14, .165, .028, M.green_paint), (.215, .12, .033, M.gold_paint))):
        lathe(f, "Bottle%d" % k, [(.001, 0), (rr, 0), (rr, h * .82), (rr * .45, h * .93), (rr * .4, h)], m, loc=(7.10 + dx, D - .055, 1.145), seg=28)
    # toilet
    cx, yb = 7.63, BY1 + .006; q = piece("Toilet")
    loft(q, "Bowl", [(cx, yb + .40, .105, .235, 0, 2.6), (cx, yb + .40, .108, .238, .012, 2.6), (cx, yb + .40, .092, .215, .06, 2.6), (cx, yb + .415, .100, .220, .19, 2.4), (cx, yb + .435, .150, .245, .30, 2.3), (cx, yb + .445, .180, .258, .375, 2.3), (cx, yb + .445, .184, .262, .395, 2.3)], M.enamel, seg=48)
    loft(q, "Seat", [(cx, yb + .452, .184, .240, .395, 2.35), (cx, yb + .452, .189, .245, .402, 2.35), (cx, yb + .452, .189, .245, .412, 2.35)], M.enamel, seg=48); loft(q, "Lid", [(cx, yb + .450, .186, .243, .415, 2.35), (cx, yb + .450, .190, .247, .420, 2.35), (cx, yb + .450, .187, .244, .432, 2.35), (cx, yb + .450, .150, .205, .438, 2.35)], M.enamel, seg=48)
    loft(q, "TankFoot", [(cx, yb + .115, .13, .11, .20, 4), (cx, yb + .115, .17, .105, .40, 5)], M.enamel, seg=32); loft(q, "Tank", [(cx, yb + .100, .185, .092, .395, 9), (cx, yb + .100, .192, .096, .41, 9), (cx, yb + .100, .200, .098, .735, 9)], M.enamel, seg=48); loft(q, "TankLid", [(cx, yb + .101, .206, .101, .735, 9), (cx, yb + .101, .210, .103, .742, 9), (cx, yb + .101, .210, .103, .760, 9), (cx, yb + .101, .203, .097, .767, 9)], M.enamel, seg=48)
    cyl(q, "Flush", (cx, yb + .10, .767), (cx, yb + .10, .775), .020, M.brass, seg=24); cyl(q, "RollArm", (7.98, BY1, .70), (7.98, BY1 + .07, .70), .006, M.brass, seg=10); cyl(q, "RollBar", (7.98, BY1 + .068, .70), (8.12, BY1 + .068, .70), .006, M.brass, seg=10); cyl(q, "Paper", (7.995, BY1 + .068, .688), (8.10, BY1 + .068, .688), .052, M.cotton, seg=28)
    # vanity, 36 in
    x0, x1, y0, y1, zt = 6.10, 7.014, BY1 + .003, 4.607, .865; v = piece("Vanity")
    box(v, "Body", (x0 + .008, y0, .16), (x1 - .008, y1 - .030, zt - .165), M.walnut, bevel=0)
    for a, b in ((x0 + .006, x0 + .024), (x1 - .024, x1 - .006)): box(v, "Side", (a, y0, .16), (b, y1 - .030, zt - .03), M.walnut, bevel=.002)
    for xx in (x0 + .03, x1 - .03):
        for yy in (y0 + .03, y1 - .06): cyl(v, "Leg", (xx, yy, 0), (xx, yy, .16), .011, M.brass, r2=.015, seg=14)
    xm = (x0 + x1) / 2
    for a, b, k in ((x0 + .010, xm - .001, xm - .035), (xm + .001, x1 - .010, xm + .035)): box(v, "Door", (a, y1 - .030, .165), (b, y1 - .011, zt - .035), M.walnut, bevel=.002); cyl(v, "Pull", (k, y1 + .014, .60), (k, y1 + .014, .74), .005, M.brass, seg=10); [cyl(v, "PullPost", (k, y1 + .014, zz), (k, y1 - .012, zz), .004, M.brass, seg=8) for zz in (.62, .72)]
    bx0, bx1, by0, by1 = xm - .235, xm + .235, y0 + .125, y0 + .125 + .335
    for nm, lo, hi in (("A", (x0, y0), (bx0, y1)), ("B", (bx1, y0), (x1, y1)), ("C", (bx0, y0), (bx1, by0)), ("D", (bx0, by1), (bx1, y1))): box(v, "Top" + nm, (*lo, zt - .03), (*hi, zt), M.quartz, bevel=.003 if nm in "AB" else 0)
    basin(v, "Basin", bx0 - .004, by0 - .004, bx1 + .004, by1 + .004, zt - .004, .13, M.enamel, wall=.010, P=2.6, seg=56); cyl(v, "BasinDrain", (xm, (by0 + by1) / 2, zt - .1335), (xm, (by0 + by1) / 2, zt - .129), .022, M.brass)
    box(v, "Splash", (x0, y0, zt), (x1, y0 + .014, zt + .09), M.quartz, bevel=.002); cyl(v, "TapBase", (xm, y0 + .07, zt), (xm, y0 + .07, zt + .12), .016, M.brass); tube(v, "Tap", [(xm, y0 + .07, zt + .10), (xm, y0 + .075, zt + .165), (xm, y0 + .14, zt + .175), (xm, y0 + .195, zt + .125)], .010, M.brass)
    for sx in (-1, 1): cyl(v, "TapCross", (xm + sx * .10, y0 + .07, zt), (xm + sx * .10, y0 + .07, zt + .045), .012, M.brass); cyl(v, "TapBar", (xm + sx * .10 - .03, y0 + .07, zt + .05), (xm + sx * .10 + .03, y0 + .07, zt + .05), .006, M.brass)
    lathe(v, "SoapB", [(.001, 0), (.030, 0), (.031, .008), (.031, .095), (.012, .115), (.011, .13)], M.ceramic_charcoal, loc=(x1 - .11, y0 + .10, zt)); cyl(v, "SoapP", (x1 - .11, y0 + .10, zt + .13), (x1 - .11, y0 + .135, zt + .145), .005, M.brass, seg=10)
    lathe(v, "Cup", [(.001, 0), (.034, 0), (.037, .095)], M.ceramic_cream, loc=(x0 + .10, y0 + .09, zt), solid=.004); [cyl(v, "Brush%d" % k, (x0 + .10 + .01 * k, y0 + .09, zt + .01), (x0 + .075 + .045 * k, y0 + .075, zt + .185), .004, m, seg=8) for k, m in enumerate((M.green_paint, M.gold_paint))]
    pot(v, "Pot", (x0 + .20, y0 + .10, zt), .035, .045, .07, M.ceramic_charcoal, M.soil); succulent(v, "Succulent", (x0 + .20, y0 + .10, zt + .065), M, seed=6)
    m = piece("Mirror"); mx0, mx1, mz0, mz1 = xm - .36, xm + .36, 1.06, 1.96
    quad(m, "Glass", mx1 - mx0, mz1 - mz0, M.mirror, (xm, BY1 + .016, (mz0 + mz1) / 2), rot=(0, 0, PI))
    for nm, lo, hi in (("L", (mx0 - .014, mz0 - .014), (mx0, mz1 + .014)), ("R", (mx1, mz0 - .014), (mx1 + .014, mz1 + .014)), ("T", (mx0, mz1), (mx1, mz1 + .014)), ("B", (mx0, mz0 - .014), (mx1, mz0))): box(m, "Frame" + nm, (lo[0], BY1 + .001, lo[1]), (hi[0], BY1 + .026, hi[1]), M.brass, bevel=.002)
    b = piece("BathLight"); box(b, "Plate", (xm - .10, BY1, 2.10), (xm + .10, BY1 + .022, 2.16), M.brass, bevel=.003); cyl(b, "Bar", (xm - .28, BY1 + .07, 2.13), (xm + .28, BY1 + .07, 2.13), .008, M.brass, seg=12); cyl(b, "Neck", (xm, BY1 + .02, 2.13), (xm, BY1 + .07, 2.13), .010, M.brass, seg=12)
    for k in (-1, 0, 1): no_shadow(sphere(b, "Globe%d" % k, (xm + k * .23, BY1 + .075, 2.075), .048, M.glow, seg=24, rings=14)); point_light(b, "Glow%d" % k, (xm + k * .23, BY1 + .16, 2.06), 7, color=(1, .87, .7), radius=.05)
    # towels, mat, basket
    w = piece("TowelShelf"); x0, x1, y0, y1 = PX1 + .02, 6.45, 6.06, D - .008
    for xx in (x0 + .010, x1 - .010):
        for yy in (y0 + .010, y1 - .010): box(w, "Post", (xx - .009, yy - .009, 0), (xx + .009, yy + .009, 1.52), M.powder, bevel=.002)
    for k, z in enumerate((.12, .56, 1.00, 1.44)): box(w, "Shelf%d" % k, (x0, y0, z), (x1, y1, z + .020), M.walnut, bevel=.003)
    sd = 70
    for z, items in ((.58, (M.cotton, M.towel_green, M.cotton)), (1.02, (M.towel_gold, M.cotton)), (1.46, (M.towel_green,))):
        for n_, mm in enumerate(items): towel(w, "Towel", (x0 + .05, y0 + .02, z + n_ * .078), (x0 + .41, y1 - .02, z + .076 + n_ * .078), mm, sd); sd += 1
    bx0, bx1, by0, by1 = x0 + .06, x1 - .06, y0 + .025, y1 - .02         # an open basket, so the rolled towels lie in it
    for nm, lo, hi in (("BasketFront", (bx0, by0, .14), (bx1, by0 + .014, .37)), ("BasketBack", (bx0, by1 - .014, .14), (bx1, by1, .37)), ("BasketL", (bx0, by0 + .012, .14), (bx0 + .014, by1 - .012, .37)), ("BasketR", (bx1 - .014, by0 + .012, .14), (bx1, by1 - .012, .37)), ("BasketFloor", (bx0 + .012, by0 + .012, .27), (bx1 - .012, by1 - .012, .28))): box(w, nm, lo, hi, M.wicker, bevel=.006, seg=2)
    [towel(w, "Rolled%d" % k, (x0 + .10 + k * .15, y0 + .05, .33), (x0 + .24 + k * .15, y1 - .05, .43), mm, 80 + k) for k, mm in enumerate((M.cotton, M.towel_gold, M.cotton))]
    lathe(w, "Jar", [(.001, 0), (.045, 0), (.048, .01), (.048, .11), (.040, .125)], M.ceramic_cream, loc=(x1 - .14, (y0 + y1) / 2, 1.46)); succulent(w, "JarPlant", (x1 - .14, (y0 + y1) / 2, 1.58), M, seed=9)
    g = piece("BathMat"); soft_box(g, "Mat", (6.98, 5.06, 0), (7.80, 5.58, .024), M.towel_green, P=9, crown=.002, lump=.006, seed=90, cuts=14, lump_freq=8)
    n = piece("HandTowel"); torus(n, "Ring", .075, .006, M.brass, loc=(7.20, BY1 + .045, 1.32), seg=36, tube=10); cyl(n, "Post", (7.20, BY1, 1.395), (7.20, BY1 + .045, 1.395), .010, M.brass, seg=12)
    drape(n, "Towel", [(-.018, -.44), (-.014, -.03), (0, .010), (.014, -.03), (.018, -.38)], .19, M.towel_gold, loc=(7.20, BY1 + .045, 1.245), rot=(0, 0, PI / 2), thick=.006, seed=22, lump=.008)


def build(M):
    for f in (shell, doors, windows, kitchen, entry, bathroom):
        f(M)
