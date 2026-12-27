"""Works out what every vertex of the baked model is made of, for the page's triplanar detail.

   node detail-dump.js ../model geo        (unpacks the two .glb files; needs three@0.128)
   python detail.py geo ../model           (writes detail-full.json and detail-lite.json)

The baked model has one picture per group and no materials. This replays furniture.py and build.py without
Blender, noting each object's box, turn and material, then matches every loose part of the model to its object.
Run it again whenever the .glb files change: the page skips the detail if the vertex counts don't match."""
import ast
import json
import math
import os
import random
import sys
import types
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OBJ = []

# What the page draws on each material. "kind" is a row of KINDS in studio/index.html.
KIND = {"none": 0, "walnut": 1, "slat": 2, "sofa": 3, "headboard": 3, "linen": 4, "cotton": 4, "gold_velvet": 5, "green_velvet": 5,
        "green_knit": 6, "green_throw": 6, "rug": 7, "wall": 8, "ceiling": 8, "powder": 9, "plastic": 9, "base": 9, "book": 10, "paper": 0,
        "shade": 4, "trunk": 0, "felt": 0, "floor": 11}


# ---------------------------------------------------------------- just enough of Blender to replay the builders
def euler(r):
    cx, sx, cy, sy, cz, sz = math.cos(r[0]), math.sin(r[0]), math.cos(r[1]), math.sin(r[1]), math.cos(r[2]), math.sin(r[2])
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


def frame(loc, rot):
    m = np.eye(4)
    m[:3, :3] = euler(rot)
    m[:3, 3] = loc
    return m


def piece(name, loc=(0, 0, 0), rz=0.0, parent=None):
    return SimpleNamespace(name=name, m=frame(loc, (0, 0, rz)))


def sub(p, name, loc=(0, 0, 0), rot=(0, 0, 0)):
    return SimpleNamespace(name=p.name + "." + name, m=p.m @ frame(loc, rot))


def rec(p, name, m, lo, hi, mat, grain=0, pts=None):
    o = SimpleNamespace(name=p.name + "." + name, m=p.m @ m, lo=np.array(lo, float), hi=np.array(hi, float), mat=mat, grain=grain,
                        visible_shadow=True, data=None)
    OBJ.append(o)
    return o


def pts_box(v):
    v = np.array(v, float)
    return v.min(0), v.max(0)


def box(p, name, lo, hi, mat, bevel=0.004, seg=2, rot=(0, 0, 0), face_mats=None):
    lo, hi = np.array(lo, float), np.array(hi, float)
    half = (hi - lo) / 2
    fm = face_mats or {}
    main = next((v for k, v in fm.items() if v in ("green_wall", "charcoal_wall", "wall", "ceiling")), mat)
    return rec(p, name, frame((lo + hi) / 2, rot), -half, half, main, int(np.argmax(half)))


def cyl(p, name, p0, p1, r, mat, r2=None, seg=24, cap=True):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    z = d / L
    a = np.cross([0, 0, 1], z)
    s, c = np.linalg.norm(a), z[2]
    R3 = np.eye(3)
    if s > 1e-9:
        k = a / s
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R3 = np.eye(3) + s * K + (1 - c) * (K @ K)
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = R3, (p0 + p1) / 2
    rr = max(r, r2 or 0)
    return rec(p, name, m, (-rr, -rr, -L / 2), (rr, rr, L / 2), mat, 2)


def sphere(p, name, c, r, mat, scale=(1, 1, 1), seg=32, rings=16):
    h = r * np.array(scale, float)
    return rec(p, name, frame(c, (0, 0, 0)), -h, h, mat)


def lathe(p, name, profile, mat, seg=48, loc=(0, 0, 0), rot=(0, 0, 0), sharp=35, solid=0.0):
    r, z = max(q[0] for q in profile), [q[1] for q in profile]
    return rec(p, name, frame(loc, rot), (-r, -r, min(z)), (r, r, max(z)), mat, 2)


def torus(p, name, R, r, mat, loc=(0, 0, 0), rot=(0, 0, 0), seg=64, tube=16, flat=1.0):
    return rec(p, name, frame(loc, rot), (-R - r, -r * flat, -R - r), (R + r, r * flat, R + r), mat)


def quad(p, name, w, h, mat, loc, rot=(0, 0, 0)):
    return rec(p, name, frame(loc, rot), (-w / 2, 0, -h / 2), (w / 2, 0, h / 2), "none")


def extrude(p, name, pts, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), rim_mat=None, bevel=0.0):
    lo, hi = pts_box([(0, y, z) for y, z in pts])
    return rec(p, name, frame(loc, rot), (-depth / 2, lo[1], lo[2]), (depth / 2, hi[1], hi[2]), mat, 2)


def tube(p, name, pts, r, mat, bezier=True, res=16, loc=(0, 0, 0), rot=(0, 0, 0)):
    lo, hi = pts_box(pts)
    o = rec(p, name, frame(loc, rot), lo - r, hi + r, mat, 2)
    o.data = SimpleNamespace(splines=[SimpleNamespace(use_cyclic_u=False)])
    return o


def soft_box(p, name, lo, hi, mat, rot=(0, 0, 0), **k):
    return box(p, name, lo, hi, mat, rot=rot)


def pillow(p, name, w, d, t, mat, loc, rot=(0, 0, 0), **k):
    return rec(p, name, frame(loc, rot), (-w / 2, -d / 2, -t / 2), (w / 2, d / 2, t / 2), mat)


def drape(p, name, profile, width, mat, loc=(0, 0, 0), rot=(0, 0, 0), **k):
    x, z = [q[0] for q in profile], [q[1] for q in profile]
    return rec(p, name, frame(loc, rot), (min(x), -width / 2, min(z)), (max(x), width / 2, max(z) + 0.01), mat, 1)


def leaves(p, name, specs, mat, loc=(0, 0, 0)):
    b = np.array([s["base"] for s in specs], float)
    L = max(s["length"] for s in specs)
    return rec(p, name, frame(loc, (0, 0, 0)), b.min(0) - L, b.max(0) + L, "none")


def mesh_from(name, verts, faces, uvs=None):
    return SimpleNamespace(v=verts, materials=[])


def add_obj(p, name, data, loc=(0, 0, 0), rot=(0, 0, 0)):
    if hasattr(data, "v"):
        lo, hi = pts_box(data.v)
        return rec(p, name, frame(loc, rot), lo, hi, "none")
    return SimpleNamespace(data=data)


def replay():
    src = {k: open(os.path.join(HERE, k + ".py")).read() for k in ("lib", "build", "bake", "furniture")}

    def grab(mod, names, ns):
        for n in ast.parse(src[mod]).body:
            if isinstance(n, ast.FunctionDef) and n.name in names:
                exec(compile(ast.Module([n], []), mod, "exec"), ns)
    lib = types.ModuleType("lib")
    for k in ("piece sub add_obj box cyl sphere lathe torus quad extrude tube soft_box pillow drape leaves mesh_from "
              "math random SimpleNamespace").split():
        setattr(lib, k, globals()[k])
    lib.Vector = lambda v: np.array(v, float)
    grab("lib", ("books_row", "books_stack"), lib.__dict__)
    bpy = types.ModuleType("bpy")
    bpy.data = SimpleNamespace(lights=SimpleNamespace(new=lambda n, k: SimpleNamespace()))
    sys.modules.update(lib=lib, bpy=bpy)

    class Mats:                                     # a material is just its name here
        books = ["book"] * 8
        art = ["none"] * 3

        def __getattr__(self, k):
            return {"green_wall": "wall", "charcoal_wall": "wall"}.get(k, k)
    M = Mats()
    ns = dict(lib.__dict__, ROOM_X=6.0, ROOM_Y=5.2, WALL_H=2.8, WALL_T=0.18, SLAB_T=0.26, m_emit=lambda *a: "none",
              m_paint=lambda n, *a, **k: "ceiling" if "Ceil" in n else "wall")
    grab("build", ("build_shell", "build_slat_wall"), ns)
    grab("bake", ("close_room",), ns)
    ns["build_shell"](M)
    ns["build_slat_wall"](M)
    sys.path.insert(0, HERE)
    import furniture
    furniture.build(M)
    ns["close_room"](M)
    return [o for o in OBJ if not o.name.startswith(("Backdrop.", "Shell.Slab"))]


# ---------------------------------------------------------------- matching the model's loose parts to those objects
def parts(pos, idx, weld=True):
    """Vertices (welded by position first) grouped into connected parts."""
    inv = np.arange(len(pos))
    if weld:
        inv = np.unique(np.round(pos * 5e3).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    par = np.arange(inv.max() + 1)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for t in inv[idx].reshape(-1, 3):
        a, b, c = find(t[0]), find(t[1]), find(t[2])
        par[b] = a
        par[find(c)] = find(a)
    return np.array([find(i) for i in range(len(par))])[inv]


SHEET = {"floor": ("Shell.Floor",), "shell": ("Shell.", "Front.", "Right.", "Ceiling.", "Rug.", "Window."),
         "big": ("Sofa.", "Bed.", "Console.", "CoffeeTable.", "Desk.", "Bookshelf.", "Arcade.", "SlatWall.", "Bench.", "Nightstand.",
                 "SofaConsole.", "Chair.", "TV.", "Pouf.")}           # as ATLAS_OF in bake.py


def sheet_of(name):
    return next((k for k, pre in SHEET.items() if name.startswith(pre)), "props")


def match(pos, idx, objs):
    b = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], 1)              # three.js axes back to Blender's
    who = np.full(len(pos), -1)
    worst = []
    comp, piecewise = parts(pos, idx), parts(pos, idx, weld=False)
    todo = [(np.where(comp == c)[0], True) for c in np.unique(comp)]
    while todo:
        sel, whole = todo.pop()
        v = np.c_[b[sel], np.ones(len(sel))]
        best = None
        for i, o in enumerate(objs):
            q = (v @ o.inv.T)[:, :3]
            lo, hi = q.min(0), q.max(0)
            err = max(np.abs(lo - o.lo).max(), np.abs(hi - o.hi).max())
            out = max((o.lo - lo).max(), (lo - o.hi).max(), (hi - o.hi).max())
            score = err if err < 0.03 else 1 + max(0, out) * 50 + float(np.prod(np.maximum(o.hi - o.lo, 0.004))) ** (1 / 3)
            if best is None or score < best[0]:
                best = (score, i)
        if whole and best[0] > 0.03:                                   # objects that touch at a corner got welded: take them apart
            todo += [(sel[piecewise[sel] == c], False) for c in np.unique(piecewise[sel])]
            continue
        who[sel] = best[1]
        if best[0] > 0.012:
            worst.append((round(float(best[0]), 3), len(sel), objs[best[1]].name, b[sel].min(0).round(2).tolist(), b[sel].max(0).round(2).tolist()))
    return who, sorted(worst, reverse=True)


def main():
    geo, out = sys.argv[1], sys.argv[2]
    objs = replay()
    for o in objs:
        o.inv = np.linalg.inv(o.m)
    print(len(objs), "objects")
    for q in ("full", "lite"):
        rows, index, meshes = [], {}, {}
        for sheet in ("floor", "shell", "shell_open", "big", "big_open", "props", "props_open"):
            name = "%s_%s" % (q, sheet)
            pos = np.fromfile("%s/%s.pos" % (geo, name), "<f4").reshape(-1, 3)
            idx = np.fromfile("%s/%s.idx" % (geo, name), "<u4")
            here = [o for o in objs if sheet_of(o.name) == sheet.split("_")[0]]
            who, worst = match(pos, idx, here)
            if "-v" in sys.argv:
                print(name, len(pos), "verts, loosest matches:", [w for w in worst if "Leaves" not in w[2]][:14])
            ids = np.zeros(len(pos), int)
            for w in np.unique(who):
                o = here[w]
                k = KIND.get(o.mat, 0)
                row = (0, 0, 0)
                if k:
                    g = o.grain                                         # 0 x, 1 y, 2 up. The bake paints wood in room axes, so follow those
                    turn = math.degrees(math.atan2(o.m[1, 0], o.m[0, 0]))
                    turn = 0 if k in (1, 2, 11) else (turn + 45) % 90 - 45      # cloth and the rest turn with their object
                    row = (k, {0: 0, 1: 2, 2: 1}[g], int(round(turn)))
                key = row + ((o.name, tuple(o.m[:3, 3])) if k in (1, 2) else ())               # every board gets its own stretch of grain
                if key not in index:
                    index[key] = len(rows)
                    rows.append(row)
                ids[who == w] = index[key]
            cut = np.flatnonzero(np.diff(ids)) + 1
            starts = np.r_[0, cut]
            runs = np.diff(np.r_[starts, len(ids)])
            meshes[name] = [len(pos)] + [int(x) for pair in zip(ids[starts], runs) for x in pair]
        path = os.path.join(out, "detail-%s.json" % q)
        json.dump({"parts": [list(r) for r in rows], "meshes": meshes}, open(path, "w"), separators=(",", ":"))
        print(path, os.path.getsize(path), "bytes,", len(rows), "parts,", sum(len(m) // 2 for m in meshes.values()), "runs")


if __name__ == "__main__":
    main()
