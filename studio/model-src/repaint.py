"""Paints only the faces of some materials again, after a change in wear.py.   python repaint.py Brass 96 lprops,lbig [shine,color,light]"""
import os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import bpy
import bmesh
import numpy as np
import build, wear
word, spp, sheets = tuple(sys.argv[1].split(",")), int(sys.argv[2]), sys.argv[3].split(","); passes = sys.argv[4].split(",") if len(sys.argv) > 4 else ["shine"]; O = H + "/web/"; t0 = time.time(); bpy.ops.wm.open_mainfile(filepath=O + "scene.blend"); sc = bpy.context.scene; new = {}
for m in list(bpy.data.materials):
    if m.name.startswith("Brass"): b = "Brushed" in m.name; q = build.m_metal(m.name + " new", build.GOLD, rough=.36 if b else .26, brushed=b); wear.brass(q); new[m.name] = q
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.startswith("full_"):
        for i, m in enumerate(o.data.materials):
            if m.name in new: o.data.materials[i] = new[m.name]
        if "UVMap" in o.data.uv_layers: o.data.uv_layers["UVMap"].active_render = True
PASS = {"color": ("DIFFUSE", {"COLOR"}), "light": ("DIFFUSE", {"DIRECT", "INDIRECT"}), "shine": ("COMBINED", {"EMIT", "GLOSSY", "TRANSMISSION", "DIRECT", "INDIRECT"})}
for sh in sheets:
    parts = []
    for nm in ("full_" + sh, "full_%s_open" % sh):
        o = bpy.data.objects.get(nm)
        if not o: continue
        ks = {i for i, m in enumerate(o.data.materials) if m.name.startswith(word)}; bm = bmesh.new(); bm.from_mesh(o.data)
        if not any(x.material_index in ks for x in bm.faces): bm.free(); continue
        c = bm.copy(); bmesh.ops.delete(c, geom=[x for x in c.faces if x.material_index not in ks], context="FACES"); me = bpy.data.meshes.new("part"); c.to_mesh(me); c.free(); [me.materials.append(m) for m in o.data.materials]; p = bpy.data.objects.new("part", me); sc.collection.objects.link(p); p.visible_shadow = o.visible_shadow; parts.append(p)
        bmesh.ops.delete(bm, geom=[x for x in bm.faces if x.material_index in ks], context="FACES"); bm.to_mesh(o.data); bm.free()
    for what in passes:
        t = time.time(); f = O + "raw/%s-%s.npy" % (sh, what); a = np.load(f).astype(np.float32); n = a.shape[0]; im = bpy.data.images.new("b", n, n, alpha=False, float_buffer=True); q = np.ones((n, n, 4), np.float32); q[..., :3] = a[::-1]; im.pixels.foreach_set(q.ravel()); im.update()
        b = sc.render.bake; b.margin = max(4, n // 256); b.margin_type = "EXTEND"; b.target = "IMAGE_TEXTURES"; b.use_clear = False; sc.cycles.samples = 6 if what == "color" else spp; sc.cycles.use_denoising = False
        for p in parts:
            for m in p.data.materials:
                nt = m.node_tree; k = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage"); k.name = "BAKE"; k.image = im
                for z in nt.nodes: z.select = False
                k.select = True; nt.nodes.active = k
            p.data.uv_layers.active = p.data.uv_layers["LM"]; bpy.ops.object.select_all(action="DESELECT"); p.select_set(True); bpy.context.view_layer.objects.active = p; bpy.ops.object.bake(type=PASS[what][0], pass_filter=PASS[what][1])
        r = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(r); z = r.reshape(n, n, 4)[::-1, :, :3]
        if word[0].startswith("Shade") and what == "light": np.save(O + "raw/%s-shade.npy" % sh, (np.abs(z - a) > 1e-4).any(-1))
        if word[0] == "Brass": np.save(O + "raw/%s-metal.npy" % sh, (np.abs(z - a) > 1e-4).any(-1))
        np.save(f, z.astype(np.float16)); bpy.data.images.remove(im); print("REPAINT", sh, what, len(parts), "%.0fs" % (time.time() - t), flush=True)
