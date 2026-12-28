"""Puts the settled shapes (settle.py) into the apartment, in place of the simple ones they started as."""
import os
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.join(HERE, "settled")


def apply(sc, skip=()):
    from wear import FLAT
    bpy.context.view_layer.update(); done = []
    for o in list(sc.objects):
        f = os.path.join(DIR, o.name + ".npz")
        if o.type != "MESH" or o.name in skip or not os.path.exists(f): continue
        z = np.load(f); V = z["V"].astype(float); me = bpy.data.meshes.new(o.name + ".rest"); me.from_pydata(V.tolist(), [], [[int(i) for i in q if i >= 0] for q in z["F"]]); me.update()
        for p in me.polygons: p.use_smooth = True
        me.materials.append(o.data.materials[0]); o.modifiers.clear(); o.data = me; done.append(o.name)
        R = z["R"].astype(float)
        if len(R) == len(V): FLAT[o.name] = (o.matrix_world.copy(), R, len(V))
    for n in GONE:
        if n in sc.objects and n not in skip and os.path.exists(os.path.join(DIR, GONE[n] + ".npz")): bpy.data.objects.remove(sc.objects[n], do_unlink=True)
    bpy.context.view_layer.update(); return done


def tuck(sc, reach=.3, rays=90):
    """Takes away what nobody can ever see: cloth pressed between a blanket and a bed. Less to load, and nothing underneath can poke through."""
    import math
    import bmesh
    dg = bpy.context.evaluated_depsgraph_get(); trees = []
    for o in sc.objects:
        if o.type not in ("MESH", "CURVE") or o.name.startswith("Block."): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); mw = o.matrix_world; V = [mw @ v.co for v in me.vertices]; q = np.array(V) if V else None
        if V: trees.append((o.name, BVHTree.FromPolygons(V, [tuple(p.vertices) for p in me.polygons]), Vector(q.min(0)) - Vector((reach,) * 3), Vector(q.max(0)) + Vector((reach,) * 3)))
        e.to_mesh_clear()
    D = []
    for i in range(rays): z = 1 - (i + .5) / rays * .98; a = i * 2.39996; s = math.sqrt(1 - z * z); D.append(Vector((s * math.cos(a), s * math.sin(a), z)))
    from plan import W, D as DEEP
    eyes = [Vector((x * .32 + .3, y * .32 + .3, z)) for x in range(29) for y in range(19) for z in (1.55, .04)]
    def seen(x, nn, near):                      # could anyone standing in the apartment, or the shiny floor, see this spot?
        for e in eyes:
            d = e - x; l = d.length
            if l > 4 or d.dot(nn) <= 0: continue
            d /= l
            if not any(t[1].ray_cast(x + nn * .0008, d, l)[0] is not None for t in near): return True
        return False
    D = D[::9] + [d for i, d in enumerate(D) if i % 9]; total = cut = 0; names = [f[:-4] for f in os.listdir(DIR) if f.endswith(".npz")] + ["Bed.Mattress"]
    for n in names:
        o = sc.objects.get(n)
        if o is None or n in ("Shower.Curtain", "HandTowel.Towel", "Hooks.Tote"): continue        # deep narrow folds: too easy to look into
        me = o.data; mw = o.matrix_world; c = np.array([mw @ Vector(b) for b in o.bound_box]); lo, hi = c.min(0), c.max(0); near = [t for t in trees if all(t[2][k] < hi[k] and t[3][k] > lo[k] for k in range(3))]; hid = set(); r3 = mw.to_3x3()
        for p in me.polygons:
            x = mw @ p.center; nn = (r3 @ p.normal).normalized(); q = nn.to_track_quat("Z", "Y"); s = x + nn * .0006
            for d in D:
                w = q @ d
                if not any(t[1].ray_cast(s, w, reach)[0] is not None for t in near if all(t[2][k] <= x[k] <= t[3][k] for k in range(3))): break
            else:
                if not any(seen(x + (mw @ me.vertices[i].co - x) * .8 if i >= 0 else x, nn, near) for i in (-1, *p.vertices[::2])): hid.add(p.index)
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); one = {f.index for f in bm.faces if f.index in hid and all(g.index in hid for v in f.verts for g in v.link_faces)}; drop = [f for f in bm.faces if f.index in one and all(g.index in one for v in f.verts for g in v.link_faces)]; total += len(bm.faces); cut += len(drop)
        lay = bm.verts.layers.int.new("was")
        for v in bm.verts: v[lay] = v.index
        bmesh.ops.delete(bm, geom=drop, context="FACES"); bm.verts.ensure_lookup_table(); keep = [v[lay] for v in bm.verts]; bm.verts.layers.int.remove(lay); bm.to_mesh(me); bm.free()
        from wear import FLAT
        if n in FLAT and len(keep) != FLAT[n][2]: m, R, _ = FLAT[n]; FLAT[n] = (m, R[keep], len(keep))
    print("tucked away %d of %d hidden faces" % (cut, total), flush=True)


GONE = {"Bed.DuvetFold": "Bed.Duvet"}      # one duvet now, with its own top edge turned back
