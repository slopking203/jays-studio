"""Real creases: cushions and pillows are blown up as cloth and allowed to wrinkle, then saved as plain meshes.
   python folds.py NAME ...   writes folds/NAME.npz (vertices in the object's own space, faces)"""
import bpy, bmesh, numpy as np, os, sys, time, math
from mathutils import Vector, noise
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "folds")


REST = []


def run(me, frames, pressure, tension, bend, grow, pin=None, damp=4.0, mass=0.25, grav=0.0, quality=6):
    REST[:] = [np.array([v.co[:] for v in me.vertices])]
    sc = bpy.context.scene; o = bpy.data.objects.new("c", me); sc.collection.objects.link(o)
    m = o.modifiers.new("Cloth", "CLOTH"); s = m.settings; s.quality = quality; s.mass = mass; s.air_damping = 2.0
    s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = tension * .35; s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = s.shear_damping = damp; s.bending_damping = .5
    s.use_pressure = pressure > 0; s.uniform_pressure_force = pressure; s.shrink_min = s.shrink_max = -grow
    s.effector_weights.gravity = grav; m.collision_settings.use_collision = False; m.collision_settings.use_self_collision = False
    if pin is not None:
        g = o.vertex_groups.new(name="pin")
        for i, w in enumerate(pin):
            if w > 0: g.add([i], float(w), "REPLACE")
        s.vertex_group_mass = "pin"; s.pin_stiffness = 1.0
    m.point_cache.frame_start = 1; m.point_cache.frame_end = frames; sc.frame_start = 1; sc.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg).to_mesh()
    V = np.array([v.co[:] for v in e.vertices]); F = [tuple(p.vertices) for p in e.polygons]
    bpy.data.objects.remove(o); return V, F


def pillow(w, d, t, seed, n=56, pressure=2.2):
    me = bpy.data.meshes.new("p"); bm = bmesh.new(); R = [[[None] * (n + 1) for _ in range(n + 1)] for _ in range(2)]
    for k, sg in enumerate((1, -1)):
        for i in range(n + 1):
            for j in range(n + 1):
                rim = i in (0, n) or j in (0, n)
                if k and rim: R[1][i][j] = R[0][i][j]; continue
                u, v = i / n * 2 - 1, j / n * 2 - 1; r = 1 - .025 * (u * v) ** 2
                z = 0 if rim else sg * (.004 + .004 * noise.noise(Vector((u * 3 + seed, v * 3, sg))))
                R[k][i][j] = bm.verts.new((u * w / 2 * r, v * d / 2 * r, z))
        for i in range(n):
            for j in range(n):
                q = (R[k][i][j], R[k][i + 1][j], R[k][i + 1][j + 1], R[k][i][j + 1]); bm.faces.new(q if sg > 0 else q[::-1])
    bm.to_mesh(me); bm.free()
    V, F = run(me, 70, pressure, 22, .12, 0.0, damp=6)
    V *= np.array([w / np.ptp(V[:, 0]), d / np.ptp(V[:, 1]), t / np.ptp(V[:, 2])]); return V, F


def cushion(size, seed, n=(46, 40, 10), grow=.035, P=6.0, pressure=.6, belly=.012):
    """A boxed seat cushion: held along its seams and underneath, with a cover cut slightly too big for its filling."""
    h = Vector(size) / 2; vs, idx, faces = [], {}, []
    def vid(p):
        k = tuple(round(c, 5) for c in p)
        if k not in idx: idx[k] = len(vs); vs.append(p)
        return idx[k]
    for ax in range(3):
        i, j = [k for k in range(3) if k != ax]
        for sg in (-1, 1):
            for a in range(n[i]):
                for b in range(n[j]):
                    q = []
                    for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0, 0, 0]; p[ax] = sg; p[i] = (a + da) / n[i] * 2 - 1; p[j] = (b + db) / n[j] * 2 - 1; q.append(vid(tuple(p)))
                    flip = (sg > 0) != (ax == 1); faces.append(q if flip else q[::-1])
    V = []; pin = []
    for p in vs:
        nr = sum(abs(c) ** P for c in p) ** (1 / P); s = [c / nr for c in p]; c = [s[k] * h[k] for k in range(3)]
        c[2] += belly * (1 - p[0] ** 2) * (1 - p[1] ** 2) * (1 if p[2] > 0 else 0)
        d = Vector(p).normalized(); r = noise.noise(Vector(c) * 7 + Vector((seed * 3.1, seed, 0))); V.append([c[k] + d[k] * .0025 * r for k in range(3)])
        flat = sorted((abs(x) for x in p), reverse=True); seam = max(0, 1 - (1 - flat[1]) * 22)
        pin.append(1.0 if p[2] < -.5 else min(1.0, seam * .55) if p[2] > .5 or p[1] < -.98 else 0.25 * (p[1] > .98))
    me = bpy.data.meshes.new("b"); me.from_pydata(V, [], faces); me.update()
    return run(me, 45, pressure, 12, .35, grow, pin, damp=8)


JOBS = {"Sofa.PillowGold": lambda: pillow(.46, .46, .17, 1), "Sofa.PillowGreen": lambda: pillow(.44, .44, .17, 4),
        "Sofa.SeatL": lambda: cushion((.91, .725, .185), 5), "Sofa.SeatR": lambda: cushion((.91, .725, .185), 6),
        "Sofa.BackCushion0": lambda: cushion((.90, .41, .19), 7, (46, 22, 10)), "Sofa.BackCushion1": lambda: cushion((.90, .41, .19), 8, (46, 22, 10)),
        "Bed.PillowL": lambda: pillow(.762, .508, .17, 11), "Bed.PillowR": lambda: pillow(.762, .508, .17, 14), "Bed.PillowCharcoal": lambda: pillow(.48, .48, .15, 13), "Bed.PillowGold": lambda: pillow(.52, .28, .12, 16, n=44),
        "Bed.Duvet": lambda: cushion((1.67, 1.365, .27), 31, (62, 50, 10), grow=.05, pressure=.35, belly=.015), "Bench.Cushion": lambda: cushion((1.17, .36, .10), 51, (60, 18, 6), grow=.03)}
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for k in sys.argv[1:] or JOBS:
        bpy.ops.wm.read_factory_settings(use_empty=True); t = time.time(); V, F = JOBS[k]()
        np.savez_compressed(os.path.join(OUT, k + ".npz"), V=V.astype(np.float32), R=REST[0].astype(np.float32), F=np.array(F, np.int32)); print(k, len(V), len(F), np.ptp(V, 0).round(3), "%.0fs" % (time.time() - t), flush=True)
