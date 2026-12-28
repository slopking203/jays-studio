"""Three things the bake gets wrong, put right in the raw sheets: run after bake, before compose.   python touch.py web
   - the chessboard: thinning the model leaves its top as two triangles that no longer know where the squares are, so the squares are looked up on the full model
   - the hanging globes: lit from inside they come out flat white; they get a glow that is fuller below than above
   - wine bottles: the glass comes out white; it becomes dark green, the labels stay"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

W = os.path.join(HERE, sys.argv[1]); LIN = lambda q: np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4)


def texels(me, tri, n, grow=2.0):
    """Every pixel a triangle covers on the sheet (and a little round it), as weights of its three corners."""
    uv = me.uv_layers["LM"].data; P = np.array([[uv[i].uv.x * n, (1 - uv[i].uv.y) * n] for i in tri.loops]); lo = np.maximum(np.floor(P.min(0) - grow).astype(int), 0); hi = np.minimum(np.ceil(P.max(0) + grow).astype(int), n)
    y, x = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]; d = (P[1, 0] - P[0, 0]) * (P[2, 1] - P[0, 1]) - (P[2, 0] - P[0, 0]) * (P[1, 1] - P[0, 1])
    if abs(d) < 1e-9: return None
    px, py = x + .5 - P[0, 0], y + .5 - P[0, 1]; b = (px * (P[2, 1] - P[0, 1]) - (P[2, 0] - P[0, 0]) * py) / d; c = ((P[1, 0] - P[0, 0]) * py - px * (P[1, 1] - P[0, 1])) / d; a = 1 - b - c
    size = max(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[0]), np.linalg.norm(P[2] - P[1])); h = abs(d) / size; m = np.minimum(np.minimum(a, b), c) >= -grow / max(h, 1); return y[m], x[m], np.stack([a[m], b[m], c[m]], 1)


def picture(mat, socket="Base Color"):
    n = next(x for x in mat.node_tree.nodes if x.type == "TEX_IMAGE" and x.name != "BAKE" and x.image and x.image.colorspace_settings.name == "sRGB"); w, h = n.image.size; a = np.empty(w * h * 4, np.float32); n.image.pixels.foreach_get(a); return a.reshape(h, w, 4)


def look(px, u): h, w = px.shape[:2]; return px[np.floor(u[:, 1] % 1 * h).astype(int) % h, np.floor(u[:, 0] % 1 * w).astype(int) % w]


def deepen(me, C):
    """Tinted books come out paler than the paint next to them."""
    k = {i: .5 if "#508B3F" in m.name else .72 for i, m in enumerate(me.materials) if "book_ency" in m.name and "#" in m.name and "#4A" not in m.name and "#5A" not in m.name}; on = np.ones(C.shape[:2], np.float32)
    for t in me.loop_triangles:
        if t.material_index in k:
            r = texels(me, t, C.shape[0])
            if r: on[r[0], r[1]] = k[t.material_index]
    C *= on[..., None]


bpy.ops.wm.open_mainfile(filepath=W + "/scene.blend")
f = lambda s, k: "%s/raw/%s-%s.npy" % (W, s, k)
# ---- the board
me = bpy.data.objects["full_lreal"].data; me.calc_loop_triangles(); C = np.load(f("lreal", "color")); n = C.shape[0]; ids = [i for i, m in enumerate(me.materials) if "chess" in m.name and "board" in m.name.lower()] or [i for i, m in enumerate(me.materials) if "chess" in m.name]
had = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=HERE + "/real/chess_set.glb"); ob = next(o for o in bpy.data.objects if o not in had and o.type == "MESH" and o.name.startswith("board")); bpy.context.view_layer.update()
src = ob.data; V = [ob.matrix_world @ v.co for v in src.vertices]; q = np.array(V); mid = (q.min(0) + q.max(0)) / 2; tree = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in src.polygons]); px = picture(src.materials[0]); su = src.uv_layers[0].data
allv = np.array([o.matrix_world @ v.co for o in bpy.data.objects if o not in had and o.type == "MESH" for v in o.data.vertices]); lo, hi = allv.min(0), allv.max(0); s = .74; cnt = 0
for t in me.loop_triangles:
    if t.material_index not in ids or t.normal.z < .95 or t.area < 5e-4: continue
    r = texels(me, t, n)
    if r is None: continue
    y, x, b = r; X = b @ np.array([me.vertices[i].co for i in t.vertices]); lx, ly = (X[:, 1] - 2.22) / s, -(X[:, 0] - 1.85) / s; lx += (lo[0] + hi[0]) / 2; ly += (lo[1] + hi[1]) / 2; out = []
    for a_, b_ in zip(lx, ly):
        h = tree.ray_cast(Vector((a_, b_, 1)), Vector((0, 0, -1)))
        if h[2] is None: h = tree.find_nearest(Vector((a_, b_, hi[2] * .1)))
        p = src.polygons[h[2]]; A, B, D = (V[i] for i in p.vertices[:3]); m = np.linalg.lstsq(np.array([[*A, 1], [*B, 1], [*D, 1]]).T, np.array([*h[0], 1]), rcond=None)[0]; out.append(sum(w * np.array(su[i].uv) for w, i in zip(m, p.loop_indices)))
    C[y, x] = LIN(look(px, np.array(out))[:, :3]); cnt += len(y)
deepen(me, C); np.save(f("lreal", "color"), C); print("board", ids, cnt, "pixels")
# ---- globes and bottles
C, S = np.load(f("lprops", "color")), np.load(f("lprops", "shine")); n = C.shape[0]; warm = LIN(np.array([1, .90, .74])); green = LIN(np.array([.12, .17, .09])); cnt = [0, 0]
for nm in ("full_lprops", "full_lprops_open"):
    o = bpy.data.objects.get(nm)
    if not o: continue
    me = o.data; me.calc_loop_triangles(); kind = {}
    for i, m in enumerate(me.materials):
        if "ceiling_lamp_01_glass" in m.name: kind[i] = None
        elif "bottles_01_glass" in m.name or "bottles_01_wine" in m.name: kind[i] = 1
    for t in me.loop_triangles:
        if t.material_index not in kind: continue
        r = texels(me, t, n)
        if r is None: continue
        y, x, b = r; k = kind[t.material_index]
        if k is None:
            N = b @ np.array([me.vertices[i].normal for i in t.vertices]); up = np.clip(N[:, 2], -1, 1)[:, None]; C[y, x] = .15; S[y, x] = warm * (.74 - .26 * up + .06 * (1 - np.abs(up))); cnt[0] += len(y)
        else:
            C[y, x] = green * np.clip(C[y, x].mean(-1, keepdims=True) / .7, .5, 1.1); cnt[1] += len(y)
np.save(f("lprops", "color"), C); np.save(f("lprops", "shine"), S); print("globes", cnt[0], "bottles", cnt[1])
# ---- the green books over the desk
me = bpy.data.objects["full_bprops"].data; me.calc_loop_triangles(); C = np.load(f("bprops", "color")); deepen(me, C); np.save(f("bprops", "color"), C)
