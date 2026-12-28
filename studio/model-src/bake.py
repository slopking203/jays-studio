"""Bakes the light into the apartment and writes one model file and a few picture sheets per room.
   python bake.py --out web --res 2048 --samples 24 [--only lbig,lkit] [--stage prep|bake|export]
   prep   builds the scene, lays every surface out on its sheet, saves web/scene.blend
   bake   paints sheets into web/raw/NAME-{light,color,shine}.npy   (needs prep; sheets can run in separate processes)
   export writes the .glb files and meta.json                         (needs prep)"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

R = math.radians
DYNAMIC = {"TV.Screen": "screen_tv", "Tripod.PhoneScreen": "screen_phone", "Arcade.Screen": "screen_arcade", "Poster.Art": "screen_frame", "Ebook.Book.Cover": "screen_ebook", "Mirror.Glass": "screen_mirror"}
MOVING = {"Arcade.Stick": "stick", "Arcade.StickBall": "stick", **{"Arcade.Btn%d" % i: "btn%d" % i for i in range(6)}}
# which sheet a thing is painted on. First letter: l living side, b bedroom, t bathroom
SHEET = [("LivingFloor.", "lfloor"), ("BedroomFloor.", "bfloor"), ("LivingShell.", "lshell"), ("BedroomShell.", "bshell"), ("BathShell.", "tshell"), ("BathFloor.", "tshell"), ("Surround.", "tshell"),
         *[(k + ".", "lreal") for k in ("Sofa", "Console", "CoffeeTable", "Bookshelf", "Pouf")], *[(k + ".", "lbig") for k in ("Rug", "Arcade", "SlatWall", "SofaConsole", "TV")],
         *[(k + ".", "lkit") for k in ("Cabinets", "Counter", "Sink", "Splash", "Uppers", "Range", "Dishwasher", "Fridge", "Island", "Stool0", "Stool1", "LivingDoor")],
         *[(k + ".", "bbig") for k in ("Bed", "Desk", "Nightstand", "Chair", "BedroomDoor", "BedroomCloset")],
         *[(k, "bprops") for k in ("Bedroom", "Laptop.", "Shelves.", "RubberPlant.", "Poster.")],
         *[(k, "tbig") for k in ("Bath", "Tub.", "Shower.", "Toilet.", "Vanity.", "Mirror.", "TowelShelf.", "HandTowel.")], ("", "lprops")]
RES = {"lfloor": 1.0, "lshell": .5, "lbig": 1.0, "lreal": 2.0, "lkit": 1.0, "lprops": 1.0, "bfloor": .5, "bshell": .5, "bbig": 1.0, "bprops": 1.0, "tshell": .5, "tbig": 1.0}
CLOSE = {"CoffeeTable.R_chess": 2.0, "CoffeeTable.": 1.5, "Sofa.Cushion": 1.6, "Bookshelf.Row": 1.0, "Sofa.R_": 1.25, "Bookshelf.Rack": .7, "Console.R_modern": .8, "Console.R_g": 1.5, "Console.R_boombox": 1.5, "Plant": .8, "potted_plant_02": .7, "pachira": .7, "LivingClock.": 1.6, "LivingUke.": 1.5, "Desk.R_metal": .8, "SofaConsole.R_": 1.5, "SofaConsole.Top": 1.5, "Rug.": 0.8, "SlatWall.": 0.6, "Arcade.": 1.25, "Island.Top": 1.6, "Counter.": 1.5, "Desk.Top": 1.8, "Bed.Duvet": 1.3, "Bed.Pillow": 1.3, "Bed.Plinth": .4,
         "Uppers.Body": .5, "Cabinets.Carcass": .3, "Fridge.Body": .6, "Dishwasher.Body": .2, "Range.Body": .4, "Shell.Ceiling": .55, "Vanity.Top": 1.6, "Ebook.": 1.6, "Laptop.": 1.5}
# what the page's fine grain should draw on each material: 0 nothing ... see DETAIL in ../index.html
KIND = [("Door Walnut", 1), ("Walnut", 1), ("Pale Oak", 1), ("Slat", 2), ("Sofa", 3), ("Headboard", 3), ("Linen", 4), ("Cotton", 4), ("Shade", 4), ("Velvet", 5), ("Knit", 6), ("Rug", 7), ("Coir", 7), ("Wicker", 3), ("Paint", 8), ("Powder", 9), ("Plastic", 9), ("Trim", 9), ("Baseboard", 9),
        ("Lacquer Gold", 15), ("Lacquer", 9), ("Book", 10), ("Oak Floor", 11), ("Brass", 15), ("Steel", 12), ("Aluminium", 12), ("Gloss", 13), ("Ceramic", 14), ("Tile", 14), ("Quartz", 14)]


LOD = {}


def sheet_of(n):
    return next(v for k, v in SHEET if n.startswith(k))


THIN = {"Shower.Curtain": .75, "HandTowel.Towel": .8, "KitchenThings.DishTowel": .55, "TowelShelf.": .7}      # settled cloth that keeps its shape with fewer points


def thin_of(n):
    return next((v for k, v in THIN.items() if n.startswith(k)), 1.0)


def kind_of(n):
    return next((v for k, v in KIND if n.startswith(k)), 0)


def b2t(v):
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


def realize(sc):
    """Every visible thing becomes a plain world-space mesh, with its bevel kept as a modifier."""
    src = [o for o in sc.objects if o.type in ("MESH", "CURVE")]
    for o in src:
        if o.type == "CURVE":
            o.data.resolution_u = 6; o.data.bevel_resolution = 2
        else:
            for m in o.modifiers:
                if m.type in ("BEVEL", "WEIGHTED_NORMAL", "SUBSURF"):
                    m.show_viewport = m.show_render = False
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); made = []
    for o in src:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); me.transform(o.matrix_world); me.name = o.name
        bev = next(((m.width, m.segments) for m in o.modifiers if m.type == "BEVEL"), (0, 0)) if o.type == "MESH" else (0, 0)
        turn = math.degrees(math.atan2(o.matrix_world[1][0], o.matrix_world[0][0])); made.append((o.name, me, bev, o.visible_shadow, (turn + 45) % 90 - 45))
    for o in sc.objects:
        if o.type == "LIGHT" and o.parent is not None:
            mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for o in list(sc.objects):
        if o.type in ("MESH", "CURVE", "EMPTY"):
            bpy.data.objects.remove(o, do_unlink=True)
    objs = []
    for name, me, bev, vis, turn in made:
        n = bpy.data.objects.new(name, me); sc.collection.objects.link(n); n.visible_shadow = vis; n["bev"], n["seg"], n["turn"] = float(bev[0]), int(bev[1]), turn; objs.append(n)
    return objs


def select_only(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def unwrap(objs):
    from wear import FLAT
    kept = {}
    for o in objs:
        if o.name in FLAT:
            mw, R0, n = FLAT[o.name]; kept[o] = [v.co.copy() for v in o.data.vertices]
            for v, r in zip(o.data.vertices, R0): v.co = mw @ Vector([float(c) for c in r])
        for l in list(o.data.uv_layers):
            if l.name == "LM": o.data.uv_layers.remove(l)
        o.data.uv_layers.active = o.data.uv_layers.new(name="LM")
    ed = lambda: (bpy.ops.object.mode_set(mode="EDIT"), bpy.ops.mesh.select_all(action="SELECT"), bpy.ops.uv.select_all(action="SELECT"))
    select_only(objs); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=R(66), island_margin=0.0, area_weight=0.0, correct_aspect=False, scale_to_bounds=False); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
    def area(o, layer, k=None):                      # how much surface, and how much of the picture it covers
        me = o.data; u = me.uv_layers[layer].data; w = q = 0.0
        for p in me.polygons:
            if k is not None and p.material_index != k: continue
            c = [u[i].uv for i in p.loop_indices]; w += p.area; q += abs(sum(c[i - 1].x * c[i].y - c[i].x * c[i - 1].y for i in range(len(c)))) / 2
        return w, q
    rest = [area(o, "LM") for o in objs if o.name not in LOD]; dens = sum(q for w, q in rest) / max(1e-9, sum(w for w, q in rest)) if rest else .02
    for o in objs:                                   # real models keep the layout their artist made: whole panels, not scraps, brought to the same sharpness as the rest. Parts that share a picture are pulled apart by the packing below
        if o.name not in LOD: continue
        me = o.data; src, dst = me.uv_layers["UVMap"].data, me.uv_layers["LM"].data
        for k in range(len(me.materials)):
            w, q = area(o, "UVMap", k); f = math.sqrt(dens * w / q) if q > 0 else 0
            for p in me.polygons:
                if p.material_index == k:
                    for l in p.loop_indices: dst[l].uv = src[l].uv * f
    for o in objs:
        k = next((f for p, f in CLOSE.items() if p in o.name), 1.0)
        if k != 1.0:
            for l in o.data.uv_layers["LM"].data: l.uv = l.uv * k
    ed(); bpy.ops.uv.pack_islands(rotate=True, margin=0.0016 if any(o.name in LOD for o in objs) else 0.0026, margin_method="FRACTION", shape_method="CONCAVE"); bpy.ops.object.mode_set(mode="OBJECT")
    for o, cs in kept.items():
        for v, c in zip(o.data.vertices, cs): v.co = c


def tag(o, k):
    """A number on every corner for the page's fine grain: material, grain direction, turn and offset."""
    me = o.data; a = me.attributes.new("_detail", "FLOAT", "CORNER"); base = []
    ext = np.ptp(np.array([v.co for v in me.vertices]), 0); turn = int(round(o["turn"])) + 45; off = k % 8
    for m in me.materials:
        n = m.name if m else ""; kd = kind_of(n); ax = {"x": 0, "y": 1, "z": 2}.get(n.rsplit(".", 1)[-1] if kd in (1, 2) else "", 0)
        if kd == 1 or kd == 2: ax = int(np.argmax(ext)); tn = 45
        elif kd == 11: ax = 0; tn = 45
        elif kd in (12, 15): ax = 0; tn = 45
        else: tn = turn
        base.append(kd + 16 * {0: 0, 1: 2, 2: 1}[ax] + 64 * tn + 8192 * off if kd else 0)
    vals = np.zeros(len(me.loops), np.float32)
    for p in me.polygons:
        vals[p.loop_start:p.loop_start + p.loop_total] = base[min(p.material_index, len(base) - 1)] if base else 0
    a.data.foreach_set("value", vals)


def with_bevels(objs):
    for o in objs:
        if o["bev"] > 0:
            b = o.modifiers.new("bevel", "BEVEL"); b.width = o["bev"]; b.segments = min(2, int(o["seg"])) if o["bev"] > .0045 else 1; b.limit_method = "ANGLE"; b.angle_limit = R(40)


def join(objs, name):
    dg = bpy.context.evaluated_depsgraph_get(); copies = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); c = bpy.data.objects.new("tmp", me); bpy.context.scene.collection.objects.link(c); c.visible_shadow = o.visible_shadow; copies.append(c)
    if len(copies) > 1:
        select_only(copies); bpy.ops.object.join()
    copies[0].name = name; return copies[0]


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def prep(outdir):
    import build
    global LOD
    from real import LOD                              # real models come at the weight Full shows them, and say how far Lite may go
    t = time.time(); sc, M = build.build_all(); build.render_settings(sc, 256, 16); bpy.context.view_layer.update()
    pieces = {}
    for o in sc.objects:
        if o.type not in ("MESH", "CURVE") or o.name.startswith("Block."): continue
        lo, hi = pieces.setdefault(o.name.split(".")[0], ([1e9] * 3, [-1e9] * 3))
        for c in ([v.co for v in o.data.vertices] if o.name in LOD else o.bound_box):      # a turned plant is much smaller than the box round it
            w = o.matrix_world @ Vector(c)
            for i in range(3): lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
    objs = realize(sc); bpy.context.view_layer.update()
    dyn = [o for o in objs if o.name in DYNAMIC or o.name.startswith("Window.Pane")]; block = [o for o in objs if o.name.startswith("Block.")]; skip = set(dyn + block); static = [o for o in objs if o not in skip]
    groups = {}
    for i, o in enumerate(static): groups.setdefault(sheet_of(o.name), []).append(o)
    meta = {"screens": {}, "sheets": sorted(groups), "pieces": {k: {"min": [round(lo[0], 3), round(lo[2], 3), round(-hi[1], 3)], "max": [round(hi[0], 3), round(hi[2], 3), round(-lo[1], 3)]} for k, (lo, hi) in pieces.items()}}
    for o in dyn:
        uv, pts = o.data.uv_layers[0].data, {}
        for li, l in enumerate(o.data.loops): pts[(round(uv[li].uv[0]), round(uv[li].uv[1]))] = b2t(o.data.vertices[l.vertex_index].co)
        key = DYNAMIC.get(o.name, o.name); meta["screens"][key] = [pts[(0, 0)], pts[(1, 0)], pts[(1, 1)], pts[(0, 1)]]
        o.name = DYNAMIC.get(o.name, o.name.replace("Window.Pane", "pane"))
    for k, g in groups.items():
        unwrap(g)
        for i, o in enumerate(g): tag(o, i)
    print("laid out %d things on %d sheets, %.0fs" % (len(static), len(groups), time.time() - t), flush=True)
    split = lambda g: ([o for o in g if o.name not in MOVING and o.visible_shadow], [o for o in g if o.name not in MOVING and not o.visible_shadow])
    def every(tagname):
        for k, g in groups.items():
            a, b = split(g)
            for s, nm in ((a, k), (b, k + "_open")):
                if s:
                    j = join(s, tagname + "_" + nm); j.visible_shadow = nm == k; j.hide_render = tagname != "full"
                    print("  %-18s %6d triangles" % (j.name, tris(j)), flush=True)
    clear = lambda: [o.modifiers.remove(m) for o in static for m in list(o.modifiers)]
    # lite: no bevels, anything round or soft thinned out. mid: what Full draws. full: what gets painted
    for o in static:
        n = len(o.data.polygons)
        if o.name in LOD: d = o.modifiers.new("thin", "DECIMATE"); d.ratio = LOD[o.name][1]
        elif n > 180 and o.name not in MOVING: d = o.modifiers.new("thin", "DECIMATE"); d.ratio = (.10 if n > 3000 else .20 if n > 700 else .38) * thin_of(o.name)
    every("lite"); clear(); with_bevels(static)
    for o in static:
        n = len(o.data.polygons)
        if n > 700 and o.name not in LOD and o.name not in MOVING: d = o.modifiers.new("thin", "DECIMATE"); d.ratio = (.30 if n > 3000 else .55) * thin_of(o.name)
    every("mid"); clear(); with_bevels(static); every("full"); mv = {}
    for o in static:
        if o.name in MOVING: mv.setdefault(MOVING[o.name], []).append(o)
    for k, g in mv.items():
        j = join(g, "move_" + k); c = sum((v.co for v in j.data.vertices), Vector()) / len(j.data.vertices); meta.setdefault("movers", {})[k] = b2t(c)
    for o in static: bpy.data.objects.remove(o, do_unlink=True)
    json.dump(meta, open(os.path.join(outdir, "meta.json"), "w"), separators=(",", ":")); bpy.ops.file.make_paths_absolute(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, "scene.blend"), compress=True); print("prep done %.0fs" % (time.time() - t), flush=True)


def bake(outdir, only, res, samples, parts="color,light,shine"):
    os.makedirs(os.path.join(outdir, "raw"), exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.join(outdir, "scene.blend")); sc = bpy.context.scene
    for o in bpy.data.objects:                       # printed pictures (marquee, book cover, fridge photo) keep their own layout
        if o.type == "MESH" and "UVMap" in o.data.uv_layers: o.data.uv_layers["UVMap"].active_render = True
    for sh in only:
        n = int(res * RES[sh]); obs = [o for o in (bpy.data.objects.get("full_" + sh), bpy.data.objects.get("full_%s_open" % sh)) if o]
        for what, typ, flt, spp in (("color", "DIFFUSE", {"COLOR"}, 6), ("light", "DIFFUSE", {"DIRECT", "INDIRECT"}, samples), ("shine", "COMBINED", {"EMIT", "GLOSSY", "TRANSMISSION", "DIRECT", "INDIRECT"}, max(8, samples * 2 // 3))):
            if what not in parts: continue
            t = time.time(); img = bpy.data.images.new("bake", n, n, alpha=False, float_buffer=True)
            for o in obs:
                for m in o.data.materials:
                    nt = m.node_tree; q = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage"); q.name = "BAKE"; q.image = img
                    for k in nt.nodes: k.select = False
                    q.select = True; nt.nodes.active = q
            b = sc.render.bake; b.margin = max(4, n // 256); b.margin_type = "EXTEND"; b.target = "IMAGE_TEXTURES"; sc.cycles.samples = spp; sc.cycles.use_denoising = False
            for i, o in enumerate(obs):
                o.data.uv_layers.active = o.data.uv_layers["LM"]; select_only([o]); b.use_clear = i == 0; bpy.ops.object.bake(type=typ, pass_filter=flt)
            a = np.empty(n * n * 4, np.float32); img.pixels.foreach_get(a); np.save(os.path.join(outdir, "raw", "%s-%s.npy" % (sh, what)), a.reshape(n, n, 4)[::-1, :, :3].astype(np.float16)); bpy.data.images.remove(img); print("BAKED %s %s %dpx %.0fs" % (sh, what, n, time.time() - t), flush=True)


def export(outdir):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(outdir, "scene.blend"))
    for o in list(bpy.data.objects):
        if o.name.startswith(("Block.", "full_")) or o.type == "LIGHT": bpy.data.objects.remove(o, do_unlink=True)
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        for l in [l for l in o.data.uv_layers if l.name != "LM"]:
            if o.name.startswith(("lite_", "mid_")): o.data.uv_layers.remove(l)
        o.data.materials.clear(); o.hide_render = False
    rooms = {"living": "l", "bedroom": "b", "bath": "t"}; own = {"screen_frame": "bedroom", "pane2": "bedroom", "screen_mirror": "bath"}
    for q, pre in (("full", "mid_"), ("lite", "lite_")):
        for room, ch in rooms.items():
            sel = [o for o in bpy.data.objects if o.name.startswith(pre + ch)] + [o for o in bpy.data.objects if o.name.startswith(("screen_", "pane", "move_")) and own.get(o.name, "living") == room]
            select_only(sel); os.makedirs(os.path.join(outdir, "plain"), exist_ok=True); f = os.path.join(outdir, "plain", "%s-%s.glb" % (room, q))
            bpy.ops.export_scene.gltf(filepath=f, export_format="GLB", use_selection=True, export_normals=False, export_materials="NONE", export_yup=True, export_apply=False, export_cameras=False, export_lights=False, export_animations=False, export_attributes=True)
            print("%s %d KB, %d triangles" % (os.path.basename(f), os.path.getsize(f) // 1024, sum(tris(o) for o in sel)), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="web"); ap.add_argument("--res", type=int, default=2048); ap.add_argument("--samples", type=int, default=24); ap.add_argument("--only", default=""); ap.add_argument("--parts", default="color,light,shine"); ap.add_argument("--stage", default="prep,bake,export"); a = ap.parse_args()
    out = os.path.join(HERE, a.out); os.makedirs(out, exist_ok=True)
    if "prep" in a.stage: prep(out)
    if "bake" in a.stage: bake(out, a.only.split(",") if a.only else list(RES), a.res, a.samples, a.parts)
    if "export" in a.stage: export(out)
