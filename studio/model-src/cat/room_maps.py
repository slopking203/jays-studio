"""What the cat needs to know about the apartment, from the scene that was baked (../web/scene.blend):
   python room_maps.py maps    cat-room.png: r = how high the sunlight through a floor point is stopped, g = highest surface below 1.25 m
                               nav.npy: floor squares taken up by furniture at cat height
   python room_maps.py light   light arriving from six sides on a grid of places, without direct sun -> cat-room.bin (with nav.npy)"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

t0 = time.time(); part = sys.argv[1]; WEB = os.path.join(HERE, "..", "web"); W = os.path.join(HERE, "work"); os.makedirs(W, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(WEB, "scene.blend")); sc = bpy.context.scene
SUN = Vector((-.12, .81, -.575)).normalized()
MAP = (-.5, -7.2, .025, 430, 300); NAV = (244, 160, .04); GRID = (np.linspace(.15, 9.6, 33), np.linspace(-6.25, -.15, 22), np.array([.10, .45, .80]))      # same numbers in ../../cat.js


def geo(pred):
    V, F = [], []
    for o in sc.objects:
        if o.type == "MESH" and pred(o):
            b = len(V); V += [o.matrix_world @ v.co for v in o.data.vertices]; F += [[b + i for i in p.vertices] for p in o.data.polygons]
    return V, F


solid = lambda o: o.name.startswith(("full_", "Block", "move_"))
if part == "maps":
    from PIL import Image
    V, F = geo(solid); T = BVHTree.FromPolygons(V, F); x0, z0, s, w, h = MAP; im = np.zeros((h, w, 3), np.uint8)
    for j in range(h):
        for i in range(w):
            x, y = x0 + (i + .5) * s, -(z0 + (j + .5) * s); f = Vector((x, y, .0005)); up = f - SUN * ((max(y, 0) + .7) / SUN.y); hit = T.ray_cast(up, SUN, (f - up).length - .002)
            if hit[0] is not None: im[j, i, 0] = min(255, max(1, round(hit[0].z * 100)))
            hit = T.ray_cast(Vector((x, y, 1.25)), Vector((0, 0, -1)), 1.249)
            if hit[0] is not None: im[j, i, 1] = min(255, max(0, round(hit[0].z * 200)))
    Image.fromarray(im).save(os.path.join(WEB, "model", "cat-room.png"), optimize=True); print("sun and heights %.0fs" % (time.time() - t0), flush=True)
    nx, nz, c = NAV; occ = np.zeros((nz, nx), bool); A = np.array([list(v) for v in V]); tri = np.array([(p[0], p[k], p[k + 1]) for p in F for k in range(1, len(p) - 1)]); P = A[tri]; P = P[(P[..., 2].max(1) > .03) & (P[..., 2].min(1) < .36)]
    e = np.maximum(np.linalg.norm(P[:, 1] - P[:, 0], axis=1), np.linalg.norm(P[:, 2] - P[:, 0], axis=1)); n = np.clip((e / .012).astype(int) + 1, 1, 560)
    for k in np.unique(n):
        a, b = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k); m = a + b <= 1.0001; a, b = a[m], b[m]; Q = P[n == k]; st = max(1, 400000 // len(a))
        for i0 in range(0, len(Q), st):
            q = Q[i0:i0 + st]; X = (q[:, None, 0] * (1 - a - b)[None, :, None] + q[:, None, 1] * a[None, :, None] + q[:, None, 2] * b[None, :, None]).reshape(-1, 3); X = X[(X[:, 2] > .03) & (X[:, 2] < .36)]
            i = np.floor(X[:, 0] / c).astype(int); j = np.floor((-X[:, 1] + 6.4) / c).astype(int); ok = (i >= 0) & (i < nx) & (j >= 0) & (j < nz); occ[j[ok], i[ok]] = True
    np.save(os.path.join(W, "nav.npy"), occ); Image.fromarray((~occ * 255).astype(np.uint8)).resize((nx * 4, nz * 4), 0).save(os.path.join(W, "nav.png")); print("floor plan", round(occ.mean(), 3), "%.0fs" % (time.time() - t0))
else:
    xs, zs, ys = GRID; r = .012; V, F, uv = [], [], []; n = len(xs) * len(zs) * len(ys) * 6 + 1; side = math.ceil(math.sqrt(n)); PX = 3; k = 0
    ax = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0))]
    def card(c, nn, a, b):
        global k
        nn, a, b = Vector(nn), Vector(a), Vector(b); a, b = (b, a) if a.cross(b).dot(nn) < 0 else (a, b); i0 = len(V); q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; V.extend(c + nn * r + (a * u + b * v) * r * .9 for u, v in q); F.append([i0, i0 + 1, i0 + 2, i0 + 3])
        cx, cy = k % side, k // side; uv.extend(((cx + (u + 1) / 2) / side, (cy + (v + 1) / 2) / side) for u, v in q); k += 1
    for y in ys:
        for z in zs:
            for x in xs:
                for q in ax: card(Vector((x, -z, y)), *q)
    lit = Vector((1.7, 0, 1.6)) + SUN * 1.2; card(lit, -SUN, SUN.orthogonal().normalized(), SUN.cross(SUN.orthogonal()).normalized())      # one card square to the sun, just inside a window
    me = bpy.data.meshes.new("probes"); me.from_pydata(V, [], F); l = me.uv_layers.new(name="P")
    for i, u in enumerate(uv): l.data[i].uv = u
    o = bpy.data.objects.new("probes", me); sc.collection.objects.link(o); mat = bpy.data.materials.new("white"); mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear(); out = nt.nodes.new("ShaderNodeOutputMaterial"); d = nt.nodes.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (1, 1, 1, 1); nt.links.new(d.outputs[0], out.inputs[0]); me.materials.append(mat)
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False; im = bpy.data.images.new("b", side * PX, side * PX, float_buffer=True); t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; nt.nodes.active = t; t.select = True
    for q in list(bpy.data.objects):
        if q.name.startswith(("lite_", "mid_")): bpy.data.objects.remove(q, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; sc.cycles.use_adaptive_sampling = False; sc.cycles.use_denoising = False; sc.render.bake.margin = 0; sc.render.bake.target = "IMAGE_TEXTURES"; sun = bpy.data.objects["Sun"].data; E = sun.energy
    def go(spp, energy, flt):
        sun.energy = energy; sc.cycles.samples = spp; bpy.ops.object.bake(type="DIFFUSE", pass_filter=flt); a = np.array(im.pixels[:], np.float32).reshape(side * PX, side * PX, 4)[..., :3]; print("  light pass %.0fs" % (time.time() - t0), flush=True)
        return np.array([a[(q // side) * PX:(q // side) * PX + PX, (q % side) * PX:(q % side) * PX + PX].mean((0, 1)) for q in range(k)])
    al = {"DIRECT", "INDIRECT"}; dark = go(128, 0, al); bounce = np.maximum(0, go(128, E, {"INDIRECT"}) - go(96, 0, {"INDIRECT"})); direct = go(32, E, {"DIRECT"})[-1] - go(32, 0, {"DIRECT"})[-1]; sh = (len(ys), len(zs), len(xs), 6, 3); L = np.nan_to_num(dark + bounce)[:-1].reshape(sh)
    VV, FF = geo(solid); T = BVHTree.FromPolygons(VV, FF); inside = np.zeros(sh[:3], bool)
    for a, y in enumerate(ys):
        for b, z in enumerate(zs):
            for c, x in enumerate(xs):
                h = [T.ray_cast(Vector((x, -z, y)), Vector(dv), 3) for dv in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))]; inside[a, b, c] = sum(1 for q, dv in zip(h, ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))) if q[0] is not None and q[1].dot(Vector(dv)) > 0) >= 3
    bad = inside | (L.max((3, 4)) < .03); ok = np.argwhere(~bad); P = np.stack([ok[:, 0] * .6, ok[:, 1], ok[:, 2]], 1)
    for q in np.argwhere(bad): j = ok[np.argmin(((P - (q[0] * .6, q[1], q[2])) ** 2).sum(1))]; L[tuple(q)] = L[tuple(j)]          # places inside furniture borrow from the nearest open one
    L[:, :, xs > 5.75] *= np.where(zs < -4.07, 1.35, 1)[None, :, None, None, None]          # the bathroom is painted a little brighter (ROOM_LIGHT in compose.py)
    v = np.round(np.sqrt(np.clip(L, 0, 1.8) / 1.8) * 255).astype(np.uint8); occ = np.load(os.path.join(W, "nav.npy")); open(os.path.join(WEB, "model", "cat-room.bin"), "wb").write(v.tobytes() + np.packbits(occ.reshape(-1).astype(np.uint8), bitorder="little").tobytes())
    print("light", v.size, "bad", round(bad.mean(), 3), "mean", L.mean((0, 1, 2, 4)).round(3), "sun", direct.round(3), "%.0fs" % (time.time() - t0))
