"""Real models: furniture, plants and things made or scanned by artists at Poly Haven (polyhaven.com, all CC0), in place of the simple ones
   furniture.py and rooms.py build. Called once from build.build_all(), before the light.   python real.py fetch   gets the files into real/.
   GONE says what makes way, PLACE() what stands where. Sizes are the models' own unless a scale is given."""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); DIR = os.path.join(HERE, "real")
# web-sized copies (12,000 triangles, 1k textures), pinned to one version
SRC = "https://raw.githubusercontent.com/ChrisWu132/real-3d-models/c1c929ca5b17bc41e84d34aa41946c78a9bdf6c4/glb/%s.glb"
USED = """sofa_02 throw_pillows_01 modern_coffee_table_01 modern_wooden_cabinet steel_frame_shelves_01 Ottoman_01 modern_arm_chair_01 metal_office_desk side_table_01
 bar_chair_round_01 modern_ceiling_lamp_01 desk_lamp_arm_01 potted_plant_01 potted_plant_02 potted_plant_04 pachira_aquatica_01 book_encyclopedia_set_01 boombox Camera_01
 vintage_video_camera Ukulele_01 gamepad gaming_console alarm_clock_01 mantel_clock_01 ceramic_vase_01 ceramic_vase_02 brass_vase_01 brass_vase_03 wooden_bowl_02
 wooden_cutting_board vintage_electric_kettle brass_pan_01 brass_pot_01 lemon food_apple_01 food_avocado_01 bananas wine_bottles_01 fancy_picture_frame_01 rubber_duck_toy
 chess_set binder_notebook cassette_player wall_clock wooden_spoon jug_01""".split()
GOLD, GREEN, CHARCOAL = "#FFC857", "#508B3F", "#3A3A3A"

# piece: names inside it that go ("" = all of it). What is not listed stays.
GONE = {"Sofa": [""], "CoffeeTable": [""], "Console": [""], "Pouf": [""], "Chair": [""], "Stool0": [""], "Stool1": [""], "RubberPlant": ["Trunk", "Leaves"], "SnakePlant": [""], "WallArt": [""], "Bookshelf": [""],
        "SofaConsole": ["Pot", "Succulent", "Books"], "Nightstand": ["Leg", "Body", "Drawer", "Knob", "Books"], "Pendant0": ["Shade", "Cord", "Rose", "Bulb"], "Pendant1": ["Shade", "Cord", "Rose", "Bulb"],
        "Desk": ["Top", "Leg", "SideRail", "FootRail", "BackRail", "Drawer", "LampBase", "LampArm", "LampHead", "Mug", "Coffee", "Notebook", "Pen", "Pot", "Succulent"],
        "Shelves": ["Row", "Cam", "Pot", "Stack", "Orb", "Speaker"], "Bench": ["Books"], "Vanity": ["Pot", "Succulent"], "TowelShelf": ["Jar"],
        "KitchenThings": ["Kettle", "Board", "Crock", "Utensil", "FruitBowl", "Fruit", "Mug", "Coffee", "Carafe", "Roll", "Cook", "HerbPot", "Herb"]}
LOD = {}            # object -> (share of triangles Full keeps, share Lite keeps)


def fetch():
    os.makedirs(DIR, exist_ok=True)
    for n in USED:
        f = os.path.join(DIR, n + ".glb")
        if not os.path.exists(f): subprocess.run(["curl", "-sfL", "-o", f, SRC % n], check=True)
    print(len(USED), "models in", DIR)


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]: fetch()
    sys.exit()

import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from lib import hexlin  # noqa: E402
from plan import D, H, PX0, PX1  # noqa: E402

R = math.radians; CACHE = {}


def alpha_of(mat):
    """The picture that says where a leaf ends, or None."""
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not b or not b.inputs["Alpha"].is_linked: return None
    n = b.inputs["Alpha"].links[0].from_node
    while n.type != "TEX_IMAGE":
        l = next((i.links[0] for i in n.inputs if i.is_linked), None)
        if l is None: return None
        n = l.from_node
    w, h = n.image.size; a = np.empty(w * h * 4, np.float32); n.image.pixels.foreach_get(a); return a.reshape(h, w, 4)[..., 3]


def cut_leaves(me, k, A, finest=.007):
    """Leaves are flat cards with a picture that is see-through round the edge; the sheets have no see-through. So the cards are cut along the outline."""
    bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.active
    for _ in range(7):
        long = {e for f in bm.faces if f.material_index == k for e in f.edges if e.calc_length() > finest * 1.6}
        if not long or len(bm.faces) > 260000: break
        bmesh.ops.subdivide_edges(bm, edges=list(long), cuts=1, use_grid_fill=False); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    h, w = A.shape
    def a(l):
        u, v = l[uv].uv; x, y = (u % 1) * w - .5, (v % 1) * h - .5; i, j = int(math.floor(x)), int(math.floor(y)); fx, fy = x - i, y - j; g = lambda p, q: A[q % h, p % w]
        return (g(i, j) * (1 - fx) + g(i + 1, j) * fx) * (1 - fy) + (g(i, j + 1) * (1 - fx) + g(i + 1, j + 1) * fx) * fy - .5
    new = []; drop = []
    for f in bm.faces:
        if f.material_index != k: continue
        L = list(f.loops); s = [a(l) for l in L]
        if min(s) >= 0: continue
        drop.append(f)
        if max(s) <= 0: continue
        P = []
        for i in range(3):
            j = (i + 1) % 3; p, q = L[i], L[j]
            if s[i] >= 0: P.append((p.vert.co.copy(), p[uv].uv.copy()))
            if (s[i] >= 0) != (s[j] >= 0): t = s[i] / (s[i] - s[j]); P.append((p.vert.co.lerp(q.vert.co, t), p[uv].uv.lerp(q[uv].uv, t)))
        new.append((P, f.smooth))
    for P, sm in new:
        f = bm.faces.new([bm.verts.new(c) for c, _ in P]); f.material_index = k; f.smooth = sm
        for l, (_, q) in zip(f.loops, P): l[uv].uv = q
    bmesh.ops.delete(bm, geom=drop, context="FACES"); bm.to_mesh(me); bm.free()


def tinted(me, k, hexcol, amount=1.0, dark=1.0):
    """Material k of a mesh in another colour: its light and dark stay, its hue goes."""
    mat = me.materials[k]; m = mat.copy(); m.name = mat.name + " " + hexcol; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); s = b.inputs["Base Color"]
    if not s.is_linked: s.default_value = hexlin(hexcol); return m
    src = s.links[0].from_socket; n = s.links[0].from_node
    while n.type != "TEX_IMAGE": n = next(i.links[0].from_node for i in n.inputs if i.is_linked)
    w, h = n.image.size; px = np.empty(w * h * 4, np.float32); n.image.pixels.foreach_get(px); px = px.reshape(h, w, 4); uv = me.uv_layers[0].data; c = []
    for p in me.polygons:                                            # how bright it is on the whole, looking only where the model really uses the picture
        if p.material_index == k: u = sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / len(p.loop_indices); c.append((*px[int(u.y % 1 * h) % h, int(u.x % 1 * w) % w, :3], p.area))
    c = np.array(c); q = c[:, :3]; q = np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4); mean = max(.004, float((q @ [.2126, .7152, .0722] * c[:, 3]).sum() / c[:, 3].sum()))
    bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(src, bw.inputs[0]); mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = dark / mean; nt.links.new(bw.outputs[0], mu.inputs[0]); mn = nt.nodes.new("ShaderNodeMath"); mn.operation = "MINIMUM"; mn.inputs[1].default_value = 1.7; nt.links.new(mu.outputs[0], mn.inputs[0])
    v = nt.nodes.new("ShaderNodeVectorMath"); v.operation = "SCALE"; v.inputs[0].default_value = hexlin(hexcol)[:3]; nt.links.new(mn.outputs[0], v.inputs["Scale"])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[0].default_value = amount; nt.links.new(src, mx.inputs[6]); nt.links.new(v.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], s); return m


def load(n, tris, box=None, drop=(), solid=None):
    """One model as one mesh: seams closed, brought down to about `tris` triangles. box keeps only the loose parts whose middle lies in it (x0, x1, y0, y1)."""
    key = (n, tris, box)
    if key in CACHE: return CACHE[key]
    had = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.join(DIR, n + ".glb")); new = [o for o in bpy.data.objects if o not in had]; bpy.context.view_layer.update(); ms = [o for o in new if o.type == "MESH"]
    for o in ms: me = o.data; me.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix()
    bpy.ops.object.select_all(action="DESELECT")
    for o in ms:
        if o.name not in bpy.context.view_layer.objects: bpy.context.scene.collection.objects.link(o)
        o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = ms[0]; me = o.data; leaf = {}
    for i, m in enumerate(me.materials):
        A = alpha_of(m); b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        if A is not None and "leaves" in m.name: leaf[i] = A
        for l in list(b.inputs["Alpha"].links): m.node_tree.links.remove(l)
        b.inputs["Alpha"].default_value = 1; b.inputs["Transmission Weight"].default_value = 0
        for l in list(b.inputs["Transmission Weight"].links): m.node_tree.links.remove(l)
        m.name = "Real " + m.name
    bm = bmesh.new(); bm.from_mesh(me); bad = [i for i, m in enumerate(me.materials) if any(k in m.name for k in ("glass", "Glass", "flame")) and not any(k in m.name for k in ("lamp_01", "wine"))]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in bad], context="FACES"); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if box:
        todo = set(bm.verts); out = []
        while todo:
            st = [todo.pop()]; isl = list(st)
            while st:
                for e in st.pop().link_edges:
                    for q in e.verts:
                        if q in todo: todo.discard(q); st.append(q); isl.append(q)
            c = sum((q.co for q in isl), Vector()) / len(isl)
            if not (box[0] <= c.x <= box[1] and box[2] <= c.y <= box[3]): out += isl
        bmesh.ops.delete(bm, geom=out, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for i, A in leaf.items(): cut_leaves(me, i, A)
    cnt = len(me.polygons)
    if leaf:                                                         # the cut pieces are loose: join them again before thinning
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5); bm.to_mesh(me); bm.free()
    if cnt > tris:
        d = o.modifiers.new("t", "DECIMATE"); d.ratio = tris / cnt; me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    me = me.copy(); me.uv_layers[0].name = "UVMap"
    for l in list(me.uv_layers)[1:]: me.uv_layers.remove(l)
    V = np.array([v.co for v in me.vertices]); lo, hi = V.min(0), V.max(0); me.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for a in [a.name for a in me.attributes if a.name in ("custom_normal", "sharp_edge")]: me.attributes.remove(me.attributes[a])
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=R(42))
    for q in new:
        try: bpy.data.objects.remove(q, do_unlink=True)
        except ReferenceError: pass
    CACHE[key] = me; return me


def put(piece, n, at, rz=0, s=1.0, tris=3000, tint=None, name=None, rot=(0, 0), box=None, lite=.34, amount=1.0, dark=1.0, only=None, shadow=True):
    """Stands model n at (x, y, z). s: one scale or three. rot: tilt about x and y first."""
    me = load(n, tris, box); s = (s,) * 3 if isinstance(s, (int, float)) else s
    if tint:
        me = me.copy()
        for i, m in enumerate(me.materials):
            if only is None or only in m.name: me.materials[i] = tinted(me, i, tint, amount, dark)
    o = bpy.data.objects.new("%s.%s" % (piece, name or "R_" + n), me); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(R(rz), 4, "Z") @ Euler((R(rot[0]), R(rot[1]), 0)).to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1)); o.visible_shadow = shadow; LOD[o.name] = (1.0, 1.0 if n in ("binder_notebook", "modern_ceiling_lamp_01", "throw_pillows_01", "mantel_clock_01") else lite); return o      # these fall apart when thinned


def top(o, x, y, below=9.0):
    """Height of o's surface under the point (x, y)."""
    bpy.context.view_layer.update(); mw = o.matrix_world; t = BVHTree.FromPolygons([mw @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); h = t.ray_cast(Vector((x, y, below)), Vector((0, 0, -1)))
    return h[0].z if h[0] else 0.0


def clear_out(sc):
    for o in list(sc.objects):
        k, _, rest = o.name.partition(".")
        if o.type == "LIGHT" or k not in GONE or not rest: continue
        if any(g == "" or (rest + ".").startswith(g) for g in GONE[k]): bpy.data.objects.remove(o, do_unlink=True)


def books(piece, x, y, z, rz, n=22, tint=None, s=1.0, first=0, name=None, tris=2600):
    """A run of n volumes out of the set of 22, each about 25 mm thick, spines facing local -y."""
    w = .55 / 22; b = None if n == 22 else (-.02 + first * w - .003, -.02 + (first + n) * w - .003 + .001, -9, 9)
    return put(piece, "book_encyclopedia_set_01", (x, y, z), rz, s, max(300, tris * n // 22), tint, name, box=b, lite=.4, amount=.9, dark=.7)


def apply(sc, M):
    clear_out(sc); G = .014                                          # the rug's thickness
    # ---- lounge
    sofa = put("Sofa", "sofa_02", (3.41, 2.0, 0), -90, 1.17, 2700, lite=.6); x, y = 3.36, 2.62
    put("Sofa", "throw_pillows_01", (3.42, 2.60, top(sofa, 3.30, 2.60) - .01), -84, .62, 1500, GOLD, "CushionGold", box=(-.6, 0, -9, 9), amount=.85); put("Sofa", "throw_pillows_01", (3.44, 1.36, top(sofa, 3.30, 1.36) - .01), -98, .62, 1500, GREEN, "CushionGreen", box=(0, .6, -9, 9), amount=.85)
    t = put("CoffeeTable", "modern_coffee_table_01", (1.85, 2.0, G), 0, 1.0, 1800, lite=.6); z = top(t, 1.85, 2.0); r = sc.objects["Remote"]; r.location.z = top(t, 1.80, 1.63)
    put("CoffeeTable", "chess_set", (1.85, 2.22, z), 90, .74, 5200, lite=.36); put("CoffeeTable", "brass_vase_03", (1.98, 1.72, top(t, 1.98, 1.72)), 0, .95, 900)
    c = put("Console", "modern_wooden_cabinet", (.262, 2.0, 0), 90, (.82, .82, .86), 7600, lite=.3); z = top(c, .26, 2.0)
    put("Console", "gaming_console", (.27, 1.42, z), 90, .92, 1100); put("Console", "gamepad", (.33, 1.80, z), 60, .62, 1900); put("Console", "boombox", (.22, 2.30, z), 90, .62, 2600); put("Console", "potted_plant_04", (.24, 2.76, z), 0, 1.15, 2600); put("Console", "brass_vase_01", (.20, 1.12, z), 0, .56, 1300)
    b = put("Bookshelf", "steel_frame_shelves_01", (.20, 3.70, 0), 90, (.072, .068, .084), 2600, lite=.5, name="Rack"); L = sorted({round(l, 3) for l in levels(b)}); print("shelf heights", L)
    f = .205; put_shelf(L, f)
    put("Pouf", "Ottoman_01", (2.16, .98, G), 8, (.66, .74, .62), 1900, GREEN, lite=.5, dark=.75)
    s = sc.objects["SofaConsole.Top"]; put("SofaConsole", "potted_plant_04", (4.07, 2.36, .80), 40, .9, 2000, name="Plant"); put("SofaConsole", "mantel_clock_01", (4.07, 1.98, .80), 90, .9, 1800); put("SofaConsole", "binder_notebook", (4.07, 1.30, .80), 84, .95, 900, box=(.2, .6, -9, 9))
    put("WallArt", "fancy_picture_frame_01", (.015, 4.72, 1.36), 90, 1.25, 900, lite=.7); put("LivingClock", "wall_clock", (PX0 - .028, 2.05, 1.60), -90, 1.05, 1300, lite=.5); put("LivingUke", "Ukulele_01", (PX0 - .036, 1.45, 1.22), -90, 1.15, 2600)
    # ---- plants
    put("SnakePlant", "potted_plant_02", (.42, .44, 0), 200, 1.0, 9000, lite=.36); put("RubberPlant", "pachira_aquatica_01", (9.36, .42, .33), 60, .82, 7000, lite=.5, box=(3.4, 4.7, -9, 9)); put("Bookshelf", "potted_plant_01", (.19, 3.52, L[-1]), 20, .44, 5200, lite=.3, name="Plant")
    # ---- work and sleep
    d = put("Desk", "metal_office_desk", (PX1 + .375, 1.15, 0), 90, (.80, .73, .957), 3400, lite=.5); z = top(d, PX1 + .39, 1.10)
    for o in sc.objects:                                             # the laptop and what is left of the old desk follow the new top
        if o.name == "Laptop": o.location.z = z
        if o.name.startswith("Desk.Mic") and o.parent and o.parent.name == "Desk": o.location.z += z - .75
    put("Desk", "desk_lamp_arm_01", (PX1 + .22, .56, z - .06), 120, .74, 3000, GOLD, amount=1, only="desk_lamp"); put("Desk", "binder_notebook", (PX1 + .44, 1.52, z), 78, .95, 900, box=(.2, .6, -9, 9)); put("Desk", "cassette_player", (PX1 + .22, 1.42, z), 70, .9, 1200); put("Desk", "ceramic_vase_01", (PX1 + .16, 1.80, z), 0, .5, 900)
    put("Chair", "modern_arm_chair_01", (6.65, 1.15, 0), -84, .84, 3600, lite=.4)
    y1 = 1.39; y2 = 1.83; q = PX1 + .11
    books("Shelves", q, .74, y1, 90, 18, "#4A4A46", .95, 0, "RowA"); put("Shelves", "vintage_video_camera", (q + .01, 1.12, y1), 110, 1.35, 2200); put("Shelves", "potted_plant_04", (q, 1.72, y1), 0, .92, 2000, name="Plant")
    put("Shelves", "Camera_01", (q, .62, y2), 100, .95, 2400); books("Shelves", q, 1.16, y2, 90, 16, GREEN, .95, 4, "RowB"); put("Shelves", "ceramic_vase_02", (q, 1.66, y2), 0, .72, 900)
    n = put("Nightstand", "side_table_01", (9.505, 3.06, 0), -90, (.82, .93, .91), 1200, "#7C543A", lite=.7, amount=.8); z = top(n, 9.5, 3.0)
    for o in sc.objects:
        if o.name.startswith("Nightstand.Lamp"): o.location.z += z - .50
    put("Nightstand", "alarm_clock_01", (9.46, 3.18, z), -80, .85, 1800); books("Nightstand", 9.50, 3.07, levels(n)[0], -90, 9, None, .74, 3, "Books"); print("nightstand", levels(n))
    # ---- kitchen
    for i, (x, y, a, col) in enumerate(((1.75, 4.16, 200, None), (2.47, 4.13, 168, None))): put("Stool%d" % i, "bar_chair_round_01", (x, y, 0), a, .92, 3600, col, lite=.36)
    for i, x in enumerate((1.75, 2.47)):
        o = put("Pendant%d" % i, "modern_ceiling_lamp_01", (x, 4.40, H - .951 * .92), 0, .92, 1700, lite=.45, shadow=False)
        glow(o)
    zt = .915; k = "KitchenThings"
    put(k, "brass_pot_01", (2.195, 6.12, zt + .034), 20, .82, 1300); put(k, "brass_pan_01", (2.57, 5.93, zt + .034), 205, 1.05, 1100); put(k, "vintage_electric_kettle", (1.62, D - .24, zt), 150, .92, 3200)
    put(k, "wooden_cutting_board", (1.20, D - .052, zt + .002), 0, .92, 700, rot=(80, 0), name="Board"); put(k, "jug_01", (1.02, D - .34, zt), 150, .85, 1200)
    v = put(k, "ceramic_vase_02", (1.86, D - .15, zt), 0, .62, 900, name="Crock")
    for i, (a, tilt) in enumerate(((20, 12), (150, 14), (260, 11))): put(k, "wooden_spoon", (1.86 + .018 * math.cos(R(a)), D - .15 + .018 * math.sin(R(a)), zt + .05), a, 1.15, 500, rot=(90 + tilt - 12, 0), name="Spoon%d" % i)
    put(k, "wine_bottles_01", (3.12, D - .13, zt), 4, (.60, .85, .92), 3600, name="Wine", lite=.4)
    put(k, "potted_plant_04", (3.80, D - .11, zt), 90, .8, 1800, name="Herb")
    bx, by = 2.18, 4.42; bw = put(k, "wooden_bowl_02", (bx, by, zt), 30, (2.35, 2.35, 1.55), 1400, name="Bowl"); fruit = [("lemon", .055, 20, 1), ("food_apple_01", .06, 95, .86), ("food_avocado_01", .06, 170, .68), ("lemon", .058, 235, 1), ("food_apple_01", .055, 305, .86), ("food_apple_01", .0, 0, .84)]
    for i, (nm, rr, a, sc_) in enumerate(fruit):
        X, Y = bx + rr * math.cos(R(a)), by + rr * math.sin(R(a)); put(k, nm, (X, Y, top(bw, X, Y) + (.058 if i == 5 else .004)), a * 2, sc_, 600, rot=(78 if nm != "food_apple_01" else 8, 0), name="Fruit%d" % i)
    put(k, "bananas", (1.72, 4.46, zt - .0), 35, .95, 2200, box=(.21, .4, -9, 9)); put(k, "binder_notebook", (2.62, 4.42, zt), 8, 1.0, 900, box=(.2, .6, -9, 9), name="Notebook")
    # ---- bath
    put("Vanity", "potted_plant_04", (6.30, 4.18, .865), 0, .62, 1400, name="Plant"); put("TowelShelf", "potted_plant_04", (6.30, 6.22, 1.46), 60, .72, 1600, name="Plant"); put("Tub", "rubber_duck_toy", (6.835, 5.86, .503), 60, .36, 1100)
    bpy.context.view_layer.update()
    for nm, x, y in (("Sofa.R_sofa_02", 3.20, 1.72), ("Sofa.R_sofa_02", 3.30, 1.00), ("Pouf.R_Ottoman_01", 2.16, .98), ("Chair.R_modern_arm_chair_01", 6.65, 1.15)): print("cat could lie on", nm, x, y, "at", round(top(sc.objects[nm], x, y), 3))


def levels(o):
    """The flat tops of a set of shelves."""
    mw = o.matrix_world; h = {}
    for p in o.data.polygons:
        n = (mw.to_3x3() @ p.normal).normalized()
        if n.z > .95: z = round((mw @ p.center).z / .02); h[z] = h.get(z, 0) + p.area
    m = max(h.values()); hs = []
    for z in sorted(h):
        if h[z] > m * .35 and (not hs or z * .02 - hs[-1] > .08): hs.append(top(o, o.matrix_world.translation.x, o.matrix_world.translation.y, z * .02 + .05))
    return hs


def put_shelf(L, f):
    y = 3.70; B = "Bookshelf"
    books(B, f, y - .06, L[0], 90, 22, "#5A5A54", 1.0, 0, "RowA"); books(B, f, y + .10, L[1], 90, 18, None, 1.0, 2, "RowB"); put(B, "ceramic_vase_01", (f, y - .26, L[1]), 0, .72, 900)
    books(B, f, y - .13, L[2], 90, 17, GREEN, 1.0, 0, "RowC"); put(B, "brass_vase_03", (f, y + .26, L[2]), 0, 1.2, 900); books(B, f, y + .12, L[3], 90, 16, "#C79A3E", 1.0, 5, "RowD"); put(B, "cassette_player", (f, y - .24, L[3]), 80, .95, 1200)


def glow(o):
    """The globe of the hanging lamp is lit from inside."""
    for i, m in enumerate(o.data.materials):
        if "glass" not in m.name: continue
        m = m.copy(); o.data.materials[i] = m; b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        for k in ("Emission Color", "Emission Strength"):
            for l in list(b.inputs[k].links): m.node_tree.links.remove(l)
        b.inputs["Emission Color"].default_value = hexlin("#FFE2B4"); b.inputs["Emission Strength"].default_value = 2.4
