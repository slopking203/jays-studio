"""raw light, colour and shine -> finished picture sheets.   python compose.py web [sheet,sheet]
   The light is cleaned of speckle on its own, so the grain and scratches in the colour stay sharp. Then exposure, tone and the grade."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from grade import grade  # noqa: E402

EXPOSURE = 1.0


def clean(a, k=None):
    """Blender's own denoiser on a plain picture: a glowing card, photographed square on."""
    n = a.shape[0]; k = k or 1 / max(1e-6, float(np.percentile(a[::2, ::2], 99.5)))
    if n > 2048:                                                     # a big sheet in four overlapping quarters, or memory runs out
        h, o = n // 2, 64; out = np.empty_like(a)
        for y in (0, h):
            for x in (0, h):
                y0, x0 = min(max(0, y - o), n - h - o), min(max(0, x - o), n - h - o); q = clean(a[y0:y0 + h + o, x0:x0 + h + o], k); out[y:y + h, x:x + h] = q[y - y0:y - y0 + h, x - x0:x - x0 + h]
        return out
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    im = bpy.data.images.new("in", n, n, alpha=False, float_buffer=True); b = np.ones((n, n, 4), np.float32); b[..., :3] = np.clip(a * k, 0, 40)[::-1]; im.pixels.foreach_set(b.ravel()); im.update()
    me = bpy.data.meshes.new("card"); me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name="u")
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = q
    m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; t.interpolation = "Closest"; e = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(t.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0]); me.materials.append(m)
    sc.collection.objects.link(bpy.data.objects.new("card", me)); cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = 1; co = bpy.data.objects.new("c", cam); co.location = (.5, .5, 1); sc.collection.objects.link(co); sc.camera = co
    r = sc.render; r.engine = "CYCLES"; r.resolution_x = r.resolution_y = n; r.resolution_percentage = 100; c = sc.cycles; c.samples = 1; c.use_adaptive_sampling = False; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.denoising_input_passes = "RGB"; c.pixel_filter_type = "BOX"; c.filter_width = .01; r.filter_size = .01
    sc.view_settings.view_transform = "Raw"; r.image_settings.file_format = "OPEN_EXR"; r.image_settings.color_depth = "16"; f = "/tmp/clean-%d.exr" % os.getpid(); r.filepath = f; bpy.ops.render.render(write_still=True)
    z = bpy.data.images.load(f); z.colorspace_settings.name = "Non-Color"; q = np.empty(n * n * 4, np.float32); z.pixels.foreach_get(q); os.remove(f); return q.reshape(n, n, 4)[::-1, :, :3] / k


def neutral(c):
    """Khronos PBR Neutral tone curve: colours stay themselves, only the very bright is folded in."""
    x = c.min(-1, keepdims=True); c = c - np.where(x < .08, x - 6.25 * x * x, .04); p = c.max(-1, keepdims=True); s = .8 - .04; d = 1 - s; q = 1 - d * d / (p + d - s)
    hi = c * (q / np.maximum(p, 1e-6)); g = 1 - 1 / (.15 * (p - q) + 1); return np.where(p < s, c, hi * (1 - g) + q * g)


def srgb(x):
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055)


def fill(a, on):
    """Spreads each painted patch into the empty space around it, so nothing dark creeps in at the seams when the picture is shown small."""
    if a.shape[0] <= 2 or on.all(): return np.where(on[..., None], a, a[on].mean(0) if on.any() else 0)
    w = on.reshape(on.shape[0] // 2, 2, on.shape[1] // 2, 2).sum((1, 3)); s = (a * on[..., None]).reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).sum((1, 3)); small = fill(s / np.maximum(w, 1)[..., None], w > 0)
    return np.where(on[..., None], a, small.repeat(2, 0).repeat(2, 1))


def near(g):
    """Average over three by three."""
    return sum(np.roll(g, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9


def blur(a, on, sigma):
    """A soft blur that never reaches across the edge of a patch."""
    r = int(sigma * 2.5) + 1; w = on[..., None].astype(np.float32); k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma ** 2))
    for ax in (0, 1): d = sum(f * np.roll(w, i - r, ax) for i, f in enumerate(k)); a = sum(f * np.roll(a * w, i - r, ax) for i, f in enumerate(k)) / np.maximum(d, 1e-6); w = w * (d > 0)
    return a


def settle(D, on):
    """Bare walls: where the cleaner gave up and left speckle, smooth it away. Shadows and corners stay as they are."""
    g = D.mean(-1, keepdims=True); m = np.abs(g - blur(g, on, 1.2)) / np.maximum(blur(g, on, 3), 1e-3); m = np.clip((blur(m, on, 4) - .025) / .03, 0, 1); print("  smoothed %.1f%% of the walls" % (100 * m[on].mean())); return D + (blur(D, on, 5) - D) * m


ROOM_LIGHT = {"t": 1.35}          # the bathroom has no window: the eye opens up a little in there


def finish(outdir, name):
    d = os.path.join(outdir, "raw"); L, C, S = (np.nan_to_num(np.load("%s/%s-%s.npy" % (d, name, k)).astype(np.float32)) for k in ("light", "color", "shine"))
    on = np.maximum(np.maximum(C, L), S).max(-1) > 0; n = C.shape[0]; p = 1 << int(np.ceil(np.log2(n)))
    if p != n: L, C, S = (np.pad(q, ((0, p - n), (0, p - n), (0, 0))) for q in (L, C, S)); on = np.pad(on, ((0, p - n), (0, p - n)))
    m = os.path.join(d, name + "-metal.npy")
    if os.path.exists(m): m = np.load(m); m = np.pad(m, ((0, p - n), (0, p - n))); S = np.where(m[..., None], blur(S, m, 1.8), S)      # thin gold poles and frames: smooth the shine along them
    m = os.path.join(d, name + "-shade.npy")
    if os.path.exists(m): m = np.load(m); m = np.pad(m, ((0, p - n), (0, p - n))); L, S = (np.where(m[..., None], blur(q, m, 2.5), q) for q in (L, S))      # lampshades glow evenly
    L, C, S = (fill(q, on)[:n, :n] for q in (L, C, S)); D = clean(L); g = np.pad(D.mean(-1), ((0, p - n), (0, p - n)))
    D = fill(np.pad(D, ((0, p - n), (0, p - n), (0, 0))), on & (near(g) > .006))[:n, :n]              # what lies hidden under a cushion or a rim is black: let its lit surroundings run in, or the edge shows as a jagged dark line
    D = settle(D, on[:n, :n]) if "shell" in name else D; im = (D * C + clean(S)) * ROOM_LIGHT.get(name[0], 1); return grade(srgb(neutral(np.maximum(im * EXPOSURE, 0))))


if __name__ == "__main__":
    out = os.path.join(HERE, sys.argv[1]); os.makedirs(out + "/model", exist_ok=True); names = sys.argv[2].split(",") if len(sys.argv) > 2 else sorted({f.split("-")[0] for f in os.listdir(out + "/raw")})
    for n in names:
        a = Image.fromarray((finish(out, n) * 255 + .5).astype(np.uint8)); a.save("%s/raw/%s.png" % (out, n)); a.save("%s/model/%s-full.webp" % (out, n), quality=80, method=6); w = a.width // 2
        a.resize((w, w), Image.LANCZOS).save("%s/model/%s-lite.webp" % (out, n), quality=78, method=6); print("SHEET", n, a.width, *(os.path.getsize("%s/model/%s-%s.webp" % (out, n, q)) // 1024 for q in ("full", "lite")), flush=True)
