"""Two lit pictures (arcade sign, laptop screen) are too small on the sheets to stay sharp, so the page hangs them itself: corners into meta.json, pictures into model/."""
import json, os, sys
import bpy
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); W = os.path.join(H, sys.argv[1] if len(sys.argv) > 1 else "web"); bpy.ops.wm.open_mainfile(filepath=W + "/scene.blend"); meta = json.load(open(W + "/meta.json")); meta["art"] = {}
for sheet, mat, name in (("lbig", "Marquee", "marquee"), ("bprops", "Screen Laptop", "laptop")):
    me = bpy.data.objects["full_" + sheet].data; k = next(i for i, m in enumerate(me.materials) if m.name.split(".")[0] == mat); p = max((p for p in me.polygons if p.material_index == k), key=lambda p: p.area); n = np.array(p.normal); q = {}
    for i in p.loop_indices: u = me.uv_layers["UVMap"].data[i].uv; v = np.array(me.vertices[me.loops[i].vertex_index].co) + n * .0015; q[(round(u[0]), round(u[1]))] = [round(float(v[0]), 4), round(float(v[2]), 4), round(float(-v[1]), 4)]
    meta["art"][name] = [q[(0, 0)], q[(1, 0)], q[(1, 1)], q[(0, 1)]]; im = Image.open(os.path.join(H, "tex", name + ".png")).convert("RGB"); im.save("%s/model/%s.webp" % (W, name), quality=86, method=6); print("ART", name, im.size, os.path.getsize("%s/model/%s.webp" % (W, name)), meta["art"][name])
json.dump(meta, open(W + "/meta.json", "w"), separators=(",", ":"))
