"""Sets the scene: materials, light, the apartment and its furniture.   python build.py --view living --res 640 --out x.png"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from lib import *  # noqa: E402,F401,F403
from plan import W, D, H, WINDOWS, PX0, PX1, BY0, BY1, CX0  # noqa: E402

SUN = (-0.12, 0.81, -0.575)


def materials():
    M = SimpleNamespace()
    M.green_wall = m_paint("Paint Green #508B3F", "#508746"); M.charcoal_wall = m_paint("Paint Charcoal #2E2E2E", CHARCOAL, rough=0.78)
    M.white_wall = m_paint("Paint Warm White", "#E9E4D8", rough=0.85); M.ceiling = m_paint("Paint Ceiling", "#F0EDE6", rough=0.9)
    M.shell = m_flat("Shell Charcoal", CHARCOAL, rough=0.72); M.base = m_flat("Baseboard Charcoal", CHARCOAL, rough=0.42); M.trim = m_flat("Trim Charcoal", CHARCOAL, rough=0.42)
    M.brass = m_metal("Brass Gold #FFC857", GOLD, rough=0.26); M.brass_brushed = m_metal("Brass Brushed", GOLD, rough=0.36, brushed=True)
    M.powder = m_flat("Powdercoat Charcoal", CHARCOAL, rough=0.5); M.plastic = m_flat("Plastic Charcoal", "#262626", rough=0.4); M.gloss = m_flat("Gloss Black", "#121212", rough=0.1, coat=0.6)
    M.cabinet = m_flat("Lacquer Charcoal", "#33342F", rough=0.45)
    M.sofa = m_fabric("Sofa Charcoal", CHARCOAL, sheen=0.65, var=0.08, fleck=0.16, weave=150, bump=0.9); M.headboard = m_fabric("Headboard Charcoal", "#353535", sheen=0.7, var=0.07, weave=260, bump=0.5)
    M.gold_velvet = m_fabric("Velvet Gold", GOLD, sheen=1.0, rough=0.8, sheen_rough=0.35, var=0.1, bump=0.15); M.green_velvet = m_fabric("Velvet Green", GREEN, sheen=1.0, rough=0.8, sheen_rough=0.35, var=0.1, bump=0.15)
    M.green_knit = m_knit("Knit Green", GREEN); M.green_throw = m_knit("Knit Throw Green", GREEN, rows=70.0, bump=0.8, direction="Y")
    M.towel_green = m_fabric("Towel Knit Green", GREEN, sheen=0.9, var=0.09, weave=210, bump=1.0); M.towel_gold = m_fabric("Towel Knit Gold", GOLD, sheen=0.9, var=0.09, weave=210, bump=1.0)
    M.gold_paint = m_flat("Lacquer Gold", GOLD, rough=0.35); M.green_paint = m_flat("Lacquer Green", GREEN, rough=0.4)
    M.floor = m_floor("Oak Floor"); M.oak_plain = m_wood("Pale Oak", "#A88B69", "#D0B48E", rough=0.5)["z"]
    M.walnut = m_wood("Walnut", "#4B2F1E", "#7C543A", rough=0.4, coat=0.15); M.door = m_wood("Door Walnut", "#432A1B", "#6E4A33", rough=0.42, coat=0.1); M.slat = m_wood("Slat Charcoal Oak", "#242424", "#353535", rough=0.4, coat=0.25, along=1.6, across=60)
    M.felt = m_fabric("Felt Black", "#191919", sheen=0.3, var=0.03); M.linen = m_fabric("Linen Cream", "#E9E2D0", sheen=0.4, var=0.04, weave=300, bump=0.5, fleck=0.05); M.cotton = m_fabric("Cotton White", "#F1EDE3", sheen=0.3, var=0.03)
    M.coir = m_fabric("Coir Mat", "#4A4238", sheen=0.2, var=0.12, weave=120, bump=1.0, fleck=0.35); M.wicker = m_fabric("Wicker Linen", "#A98658", sheen=0.1, var=0.12, weave=70, bump=1.0, fleck=0.3)
    M.rug = m_rug("Rug Cream", "#E4DCC8", accent_hex="#C9BFA8")
    M.ceramic_charcoal = m_flat("Ceramic Charcoal", "#2A2A2A", rough=0.6); M.ceramic_cream = m_flat("Ceramic Cream", "#E8E0CE", rough=0.3, coat=0.4); M.enamel = m_flat("Ceramic Enamel", "#EFECE4", rough=0.14, coat=0.5)
    M.paper = m_flat("Paper", "#EFEADF", rough=0.7); M.plate = m_flat("Ceramic Plate", "#EAE6DB", rough=0.4); M.soil = m_flat("Soil", "#2B1F17", rough=0.95)
    M.lemon = m_flat("Fruit Lemon", "#F2C230", rough=0.45); M.apple = m_flat("Fruit Apple", "#6E9A35", rough=0.35, coat=0.3)
    M.alu = m_metal("Aluminium Dark", "#5A5C5E", rough=0.38); M.steel = m_metal("Steel", "#A9ACAB", rough=0.32, brushed=True); M.steel_dark = m_flat("Powdercoat Steel", "#3A3B3B", rough=0.45); M.iron = m_flat("Powdercoat Iron", "#1C1C1C", rough=0.6)
    M.quartz = m_quartz("Quartz Cream"); M.tile_green = m_tile("Tile Green", "#4C8A3C", 0.15, 0.075, vary=0.20); M.tile_floor = m_tile("Tile Floor Charcoal", "#4A4B48", 0.305, 0.305, grout="#8E8B82", gap=0.004, vary=0.10, rough=0.35, floor=True, brick=False, coat=0.1)
    M.glass = m_glass("Glass"); M.leaf_rubber = m_leaf("Leaf Rubber", "#2F6B2C", "#173F1B", rough=0.22); M.leaf_snake = m_leaf("Leaf Snake", "#3E6B35", "#1F4423", edge_hex="#D9C56A", rough=0.3, bands=True); M.leaf_soft = m_leaf("Leaf Pothos", "#5E9A45", "#2F6B2C", rough=0.35)
    M.trunk = m_wood("Trunk", "#4A3A2A", "#6B5640", rough=0.8)["z"]; M.shade = m_shade("Shade Linen", "#EFE4CB")
    M.tv = m_screen("Screen TV", "tv.png", 1.5); M.laptop = m_screen("Screen Laptop", "laptop.png", 1.8); M.arcade = m_screen("Screen Arcade", "arcade.png", 2.6); M.marquee = m_screen("Marquee", "marquee.png", 1.6); M.phone = m_screen("Screen Phone", "phone.png", 2.0)
    M.keys = m_print("Keys", "keys.png", rough=0.45); M.remote = m_print("Remote Top", "remote.png", rough=0.4); M.poster = m_print("Poster", "poster.png", rough=0.6); M.cover = m_print("Ebook Cover", "cover.png", rough=0.6); M.art = [m_print("Art %d" % i, "art%d.png" % i, rough=0.6) for i in range(3)]
    M.bulb = m_emit("Bulb Warm", "#FFD9A0", 14.0); M.ring = m_emit("Ring Light", "#FFF1DC", 5.0); M.led = m_emit("LED Gold", GOLD, 9.0); M.glow = m_emit("Globe Warm", "#FFE2B4", 2.6); M.strip = m_emit("Strip Warm", "#FFDDA8", 26.0); M.pane = m_emit("Window Light", "#EAF2FF", 1.0)
    M.mirror = m_metal("Mirror", "#E6EAEA", rough=0.02, var=0.0)
    M.books = [m_flat("Book %s" % n, h, rough=0.75) for n, h in [("green", GREEN), ("charcoal", CHARCOAL), ("gold", GOLD), ("cream", "#E9E2D0"), ("deep green", "#2F5A2A"), ("stone", "#8E877A"), ("white", "#F1EDE3"), ("tan", "#B9976B")]]
    return M


def slat_wall(M, y0=0.75, y1=3.25):
    p = piece("SlatWall"); box(p, "Felt", (0, y0, 0), (0.008, y1, H), M.felt, bevel=0); pitch, w = 0.0403, 0.027
    for i in range(int((y1 - y0) / pitch)):
        y = y0 + 0.007 + i * pitch; box(p, "Slat.%02d" % i, (0.008, y, 0), (0.031, y + w, H), M.slat, bevel=0.0025)


def lighting(sc, sun=5.0, sky=95.0):
    w = bpy.data.worlds.new("Sky"); sc.world = w; bg = next(n for n in w.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"); bg.inputs["Color"].default_value = (0.76, 0.86, 1.0, 1); bg.inputs["Strength"].default_value = 0.6
    L = bpy.data.lights.new("Sun", "SUN"); L.energy = sun; L.angle = math.radians(1.2); L.color = (1.0, 0.93, 0.80); o = bpy.data.objects.new("Sun", L); sc.collection.objects.link(o); o.rotation_euler = Vector(SUN).normalized().to_track_quat("-Z", "Y").to_euler()
    for i, (a, b) in enumerate(WINDOWS):                                # daylight arriving through each window
        A = bpy.data.lights.new("Sky%d" % i, "AREA"); A.shape = "RECTANGLE"; A.size, A.size_y = b - a, 1.5; A.energy = sky; A.color = (0.86, 0.93, 1.0); q = bpy.data.objects.new("Sky%d" % i, A); sc.collection.objects.link(q)
        q.location = ((a + b) / 2, 0.035, 1.6); q.rotation_euler = Vector((0, 1, -0.12)).to_track_quat("-Z", "Y").to_euler(); q.visible_camera = False; q.visible_glossy = True


def cam(sc, loc, target, lens):
    c = bpy.data.cameras.new("Cam"); c.lens = lens; c.sensor_width = 36; c.clip_start = 0.03; o = bpy.data.objects.new("Cam", c); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.camera = o; return o


VIEWS = {"start": ((4.9, 6.0, 1.55), (3.1, 2.2, 1.0), 20), "living": ((5.3, 1.7, 1.55), (0.5, 2.6, 0.95), 20), "tvside": ((0.7, 3.2, 1.55), (4.2, 1.0, 0.7), 20), "kitchen": ((4.3, 3.2, 1.55), (1.5, 6.4, 1.05), 20), "sink": ((3.0, 5.0, 1.55), (2.4, 6.4, 1.0), 20),
         "bed": ((6.1, 3.3, 1.55), (9.2, 1.4, 0.8), 20), "desk": ((8.0, 2.95, 1.55), (5.9, 0.9, 1.0), 20), "bath": ((5.95, 5.3, 1.55), (8.0, 5.0, 0.75), 18), "vanity": ((7.6, 5.4, 1.55), (6.3, 4.2, 1.0), 19), "door": ((3.6, 3.7, 1.55), (6.2, 3.2, 1.2), 22), "arcade": ((3.4, 4.3, 1.55), (5.6, 3.9, 1.0), 22), "shelf": ((1.9, 3.3, 1.45), (0.2, 3.7, 1.25), 26), "sofafront": ((1.0, 2.0, 1.45), (3.4, 2.0, .5), 24), "wallright": ((3.9, 2.6, 1.55), (5.64, 1.5, 1.3), 20), "island": ((3.4, 3.4, 1.5), (2.1, 4.4, .95), 26), "nightstand": ((8.2, 3.5, 1.5), (9.5, 2.9, .6), 26), "shelves": ((7.3, 1.2, 1.55), (5.8, 1.15, 1.35), 26), "counter": ((2.4, 5.2, 1.5), (2.2, 6.4, 1.0), 20), "art": ((1.8, 3.2, 1.6), (0, 3.7, 1.9), 26), "chair": ((7.3, 2.6, 1.3), (6.3, 1.1, .5), 26), "duck": ((6.4, 5.4, 1.4), (7.2, 5.9, .5), 24), "tripod": ((4.75, 2.3, 1.55), (5.2, .4, 1.0), 22)}


def render_settings(sc, res, samples, aspect=1.5):
    sc.render.engine = "CYCLES"; c = sc.cycles; c.device = "CPU"; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.max_bounces = 7; c.diffuse_bounces = 5; c.glossy_bounces = 3; c.transmission_bounces = 3; c.transparent_max_bounces = 6; c.sample_clamp_indirect = 4.0; c.caustics_reflective = c.caustics_refractive = False; c.use_light_tree = True
    sc.render.resolution_x, sc.render.resolution_y = int(res * aspect), res; sc.render.resolution_percentage = 100; sc.render.image_settings.file_format = "PNG"; sc.view_settings.view_transform = "Khronos PBR Neutral"; sc.view_settings.look = "None"; sc.render.use_persistent_data = True


def build_all(wear=True, **k):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; M = materials()
    import furniture, rooms
    slat_wall(M); furniture.build(M); rooms.build(M)
    if os.environ.get("REAL") != "0":          # REAL=0 leaves out the real models, for comparing
        import real; real.apply(sc, M)
    lighting(sc, **k)
    if os.environ.get("OVERHEAD") != "0":      # OVERHEAD=0 draws the old daylight, for comparing
        import overhead; overhead.apply(sc, M)
    if wear:
        import wear as we
        we.creased(sc); import rest; rest.apply(sc); rest.tuck(sc); we.apply(M)
    return sc, M


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--view", default="living"); ap.add_argument("--res", type=int, default=360); ap.add_argument("--samples", type=int, default=16); ap.add_argument("--out", default="/root/work/r"); ap.add_argument("--wear", type=int, default=0); ap.add_argument("--exp", type=float, default=0)
    a = ap.parse_args(); t = time.time(); sc, M = build_all(bool(a.wear)); print("objects", len(sc.objects), "%.1fs" % (time.time() - t), flush=True); render_settings(sc, a.res, a.samples); sc.view_settings.exposure = a.exp
    for v in a.view.split(","):
        cam(sc, *VIEWS[v]); sc.render.filepath = "%s_%s.png" % (a.out, v); bpy.ops.render.render(write_still=True)
    print("done %.0fs" % (time.time() - t))
