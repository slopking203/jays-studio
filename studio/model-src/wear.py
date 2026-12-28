"""Signs of use, added to the studio's materials: dust, scratches, scuffs, worn edges, tarnish, creases.
   Everything is placed by where a surface sits in the room, so no two objects match and nothing is spread evenly:
   dust settles on what faces up and in corners, wear shows on edges and where hands and feet go."""
import bpy
from lib import NT, hexlin

WEAR = 0.8          # how strong every sign of use is: 1 = as first built, 0.8 = 20% weaker, 0 = brand new. The page draws the finest marks itself: keep WEAR in ../index.html the same

RINGS = [(1.66, 2.23, 0.40, 0.041, 0.55), (1.70, 2.26, 0.40, 0.041, 0.35), (2.05, 1.85, 0.40, 0.040, 0.4), (6.30, 0.78, 0.75, 0.040, 0.4)]   # where mugs stood on the coffee table


class W(NT):
    """An existing material, opened up again for editing."""
    def __init__(self, mat):
        self.mat, self.nt = mat, mat.node_tree
        self.bsdf = next(n for n in self.nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        self.g = self.n("ShaderNodeNewGeometry")
        self.P = self.g.outputs["Position"]

    def src(self, socket):
        s = self.bsdf.inputs[socket]
        if s.is_linked:
            return s.links[0].from_socket
        if socket == "Base Color":
            c = self.n("ShaderNodeRGB"); c.outputs[0].default_value = s.default_value[:]; return c.outputs[0]
        v = self.n("ShaderNodeValue"); v.outputs[0].default_value = s.default_value; return v.outputs[0]

    def at(self, scale=(1, 1, 1), rot=(0, 0, 0), shift=(0, 0, 0), warp=0.0):
        v = self.P
        if warp:
            nz = self.n("ShaderNodeTexNoise"); self.link(v, nz.inputs["Vector"]); nz.inputs["Scale"].default_value = 2.2
            m = self.n("ShaderNodeVectorMath", operation="MULTIPLY_ADD"); self.link(nz.outputs["Color"], m.inputs[0])
            m.inputs[1].default_value = (warp,) * 3; self.link(v, m.inputs[2]); v = m.outputs[0]
        r = self.n("ShaderNodeMapping"); self.link(v, r.inputs[0]); r.inputs["Rotation"].default_value = rot; r.inputs["Location"].default_value = shift
        s = self.n("ShaderNodeVectorMath", operation="MULTIPLY"); self.link(r.outputs[0], s.inputs[0]); s.inputs[1].default_value = scale
        return s.outputs[0]

    def mul(self, *a):
        o = a[0]
        for b in a[1:]:
            o = self.math("MULTIPLY", o, b)
        return o

    def mix(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="RGBA"); self.link(fac, m.inputs[0]) if not isinstance(fac, float) else setattr(m.inputs[0], "default_value", fac)
        self.link(a, m.inputs[6])
        if isinstance(b, str): m.inputs[7].default_value = hexlin(b)
        else: self.link(b, m.inputs[7])
        return m.outputs[2]

    # ---- masks, 0 to 1
    def up(self, lo=0.6, hi=0.95):
        s = self.n("ShaderNodeSeparateXYZ"); self.link(self.g.outputs["Normal"], s.inputs[0]); return self.maprange(s.outputs[2], lo, hi, 0, 1)

    def height(self, z0, z1):
        s = self.n("ShaderNodeSeparateXYZ"); self.link(self.P, s.inputs[0]); return self.maprange(s.outputs[2], z0, z1, 1, 0)

    def patch(self, scale, lo, hi, shift=0.0):
        return self.maprange(self.noise(self.at((scale,) * 3, shift=(shift, shift * .7, 0)), 1.0, 4, 0.6), lo, hi, 0, 1, smooth=True)

    def corner(self, dist=0.12):
        a = self.n("ShaderNodeAmbientOcclusion", samples=1); a.inputs["Distance"].default_value = dist
        return self.math("SUBTRACT", 1.0, a.outputs["AO"])

    def edge(self, r=0.004, gain=3.5):
        b = self.n("ShaderNodeBevel", samples=2); b.inputs["Radius"].default_value = r
        d = self.n("ShaderNodeVectorMath", operation="DOT_PRODUCT"); self.link(b.outputs[0], d.inputs[0]); self.link(self.g.outputs["Normal"], d.inputs[1])
        return self.math("MULTIPLY", self.math("SUBTRACT", 1.0, d.outputs["Value"]), gain, clamp=True)

    def scratch(self, across, along, width, rot, shift, keep=(0.52, 0.6)):
        """Fine lines that wander, come in patches and break off."""
        n = self.noise(self.at((along, across, across), rot=rot, shift=(shift, -shift, shift), warp=0.03), 1.0, 1.0, 0.3)
        line = self.maprange(self.math("ABSOLUTE", self.math("SUBTRACT", n, 0.5)), 0.0, width, 1, 0)
        return self.mul(line, self.patch(3.1, keep[0], keep[1], shift), self.patch(14.0, 0.45, 0.6, shift + 3))

    def hairs(self, across=60, width=0.012, keep=(0.5, 0.62)):
        out = None
        for i, a in enumerate((0.25, 1.25, 2.2)):
            s = self.scratch(across * (1 + 0.3 * i), 2.6, width, (0, 0, a), 5.3 * i + 1.7, keep)
            out = s if out is None else self.math("MAXIMUM", out, s)
        return out

    # ---- finish
    def done(self, col=None, rough=None, height=None, dist=0.002, strength=0.6):
        if col is not None: self.link(col, self.bsdf.inputs["Base Color"])
        if rough is not None: self.link(rough, self.bsdf.inputs["Roughness"])
        if height is not None:
            old = self.bsdf.inputs["Normal"].links[0].from_socket if self.bsdf.inputs["Normal"].is_linked else None
            b = self.n("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
            self.link(height, b.inputs["Height"])
            if old: self.link(old, b.inputs["Normal"])
            self.link(b.outputs[0], self.bsdf.inputs["Normal"])

    def less(self, clean, worn):
        """Between the clean and the worn version of a number, by WEAR."""
        return self.math("ADD", self.mul(clean, 1.0 - WEAR), self.mul(worn, WEAR))

    def tone(self, col, k=0.55, dist=0.35):
        """The last step for a color: tone the wear down by WEAR, then add the corner shadows, which are not wear."""
        def bend(c, g):                                # blended as the eye sees it, or light scratches on dark wood would lose less than the rest
            n = self.n("ShaderNodeGamma"); self.link(c, n.inputs[0]); n.inputs[1].default_value = g; return n.outputs[0]
        return self.occlude(bend(self.mix(float(WEAR), bend(self.src("Base Color"), 1 / 2.2), bend(col, 1 / 2.2)), 2.2), k, dist)

    def occlude(self, col, k=0.55, dist=0.35):
        """Extra ambient occlusion on top of the traced light: corners and undersides sit darker."""
        a = self.n("ShaderNodeAmbientOcclusion", samples=2); a.inputs["Distance"].default_value = dist
        return self.value_mul(col, self.maprange(a.outputs["AO"], 0.0, 0.9, 1.0 - k, 1.0))


DUST = "#B9B1A2"


def dust(t, col, amount=0.35):
    lay = t.mul(t.up(), t.maprange(t.noise(t.at((5, 5, 5)), 1.0, 5, 0.65), 0.3, 0.75, 0.25, 1), amount)
    nook = t.mul(t.up(0.3, 0.9), t.corner(0.07), 0.55)
    specks = t.mul(t.up(), t.maprange(t.noise(t.at((420,) * 3), 1.0, 0, 0.5), 0.72, 0.78, 0, 0.45))
    return t.mix(t.math("MINIMUM", t.math("ADD", t.math("ADD", lay, nook), specks), 0.8), col, DUST), lay


def wood(mat):
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness")
    fade = t.patch(1.6, 0.35, 0.7, 2.0); col = t.value_mul(col, t.maprange(fade, 0, 1, 0.9, 1.14))
    e = t.mul(t.edge(0.005), t.patch(9, 0.35, 0.6)); col = t.mix(t.mul(e, 0.75), col, "#A87B55")
    s = t.hairs(48, 0.020, (0.47, 0.60)); col = t.mix(t.mul(s, 0.5), col, "#B98F68")
    deep = t.mul(t.scratch(12, 1.4, 0.009, (0, 0, 0.7), 11.0, (0.50, 0.56)), 1.0); col = t.mix(t.mul(deep, 0.8), col, "#2A180D")
    dent = t.maprange(t.noise(t.at((34, 60, 34), rot=(0, 0, 0.6)), 1.0, 0, 0.5), 0.80, 0.86, 0, 1, smooth=True); col = t.value_mul(col, t.maprange(dent, 0, 1, 1, 0.6))
    for (x, y, z, rr, k) in RINGS:
        v = t.n("ShaderNodeVectorMath", operation="DISTANCE"); t.link(t.P, v.inputs[0]); v.inputs[1].default_value = (x, y, z)
        ring = t.maprange(t.math("ABSOLUTE", t.math("SUBTRACT", v.outputs["Value"], rr)), 0.0008, 0.0030, 1, 0, smooth=True)
        col = t.mix(t.mul(ring, t.patch(20, 0.3, 0.6, x), k), col, "#C9A888")
    col, lay = dust(t, col, 0.16); col = t.tone(col)
    t.done(col, t.less(r, t.math("ADD", r, t.mul(lay, 0.8))), t.math("SUBTRACT", 1.0, t.mul(t.math("ADD", t.mul(dent, 1.0), t.mul(deep, 0.6)), WEAR)), 0.003, 0.7)


def floor(mat):
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness")
    path = t.patch(0.8, 0.38, 0.68, 4.0); col = t.value_mul(col, t.maprange(path, 0, 1, 1.03, 0.9))
    s = t.hairs(38, 0.012, (0.47, 0.58)); col = t.mix(t.mul(s, 0.55), col, "#EBD9BC")
    d = t.scratch(9, 0.9, 0.0035, (0, 0, 1.0), 21.0, (0.5, 0.56)); d2 = t.scratch(11, 1.1, 0.004, (0, 0, -0.5), 33.0, (0.54, 0.6)); d = t.math("MAXIMUM", d, d2)
    col = t.mix(t.mul(d, 0.7), col, "#6B4C31")
    scuff = t.mul(t.maprange(t.noise(t.at((7, 30, 7), rot=(0, 0, 0.5)), 1.0, 3, 0.7), 0.66, 0.76, 0, 1, smooth=True), t.patch(1.7, 0.5, 0.65, 8)); col = t.mix(t.mul(scuff, 0.35), col, "#4A3A2C")
    col, lay = dust(t, col, 0.10); col = t.tone(col, 0.5)
    t.done(col, t.less(r, t.math("ADD", r, t.mul(path, 0.18))), t.math("SUBTRACT", 1.0, t.mul(d, WEAR)), 0.0015, 0.5)


def cloth(mat, fold=0.010, size=3.0, worn=0.16, lint=0.35, mask=(0.42, 0.7)):
    """Soft creases as relief, seat wear as fading, a little lint and dust on top."""
    t = W(mat); col = t.src("Base Color")
    def crease(sc, rot, sh, w):                     # long soft valleys with a rounded floor
        n = t.noise(t.at(sc, rot=rot, shift=(sh, sh * .6, sh), warp=0.05), 1.0, 0.0, 0.5)
        v = t.maprange(t.math("ABSOLUTE", t.math("SUBTRACT", n, 0.5)), 0.0, w, 1, 0, smooth=True)
        return v
    a = t.mul(crease((size * .5, size * 1.9, size * .9), (0, 0, 0.35), 1.0, 0.075), t.patch(1.9, mask[0], mask[1], 1))
    b = t.mul(crease((size * 1.0, size * 3.4, size * 3.0), (0.3, 0.2, -0.75), 9.0, 0.06), t.patch(2.6, mask[0] + .03, mask[1], 6), 0.55)
    slump = t.noise(t.at((3.2, 3.2, 3.2)), 1.0, 0.0, 0.5)
    h = t.math("SUBTRACT", t.mul(slump, 1.6), t.mul(t.math("ADD", a, b), 0.22, WEAR))
    shade = t.math("ADD", a, b)
    fade = t.mul(t.patch(2.6, 0.4, 0.7, 5), t.up(0.2, 0.9)); col = t.value_mul(col, t.math("SUBTRACT", t.maprange(fade, 0, 1, 1.0, 1.0 + worn * 1.6), t.mul(shade, 0.05)))
    fl = t.mul(t.maprange(t.noise(t.at((190, 190, 190)), 1.0, 1, 0.5), 0.735, 0.765, 0, 1), t.patch(6, 0.45, 0.62, 2)); col = t.mix(t.mul(fl, lint), col, "#CFC8BA")
    lay = t.mul(t.up(0.75, 1.0), t.patch(4, 0.3, 0.8), 0.10); col = t.mix(lay, col, DUST); col = t.tone(col, 0.6, 0.3)
    t.done(col, None, h, fold, 0.8)


def brass(mat):
    """Clean brass: well kept, so only a breath of darkening in the joints and a few hairlines that show against the light."""
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness")
    col = t.mix(t.mul(t.corner(0.02), 0.06), col, "#8A6426"); s = t.hairs(140, 0.03, (0.52, 0.66)); col = t.mix(t.mul(s, 0.07), col, "#FFF0C8")
    col, lay = dust(t, col, 0.02); col = t.tone(col, 0.20, 0.08)
    t.done(col, t.math("ADD", r, t.math("ADD", 0.06, t.mul(lay, 0.10, WEAR))), t.noise(t.at((3,) * 3), 1.0, 1, 0.5), 0.0001, 0.02)


def hard(mat, bare="#8b8a86", d=0.22, scr=0.5):
    """Painted metal, plastic, ceramics, book covers: chipped edges, hairlines, dust."""
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness")
    e = t.mul(t.edge(0.003), t.patch(16, 0.42, 0.6)); col = t.mix(t.mul(e, 0.8), col, bare)
    s = t.hairs(80, 0.018, (0.5, 0.62)); col = t.mix(t.mul(s, scr), col, bare)
    smudge = t.patch(8, 0.4, 0.7, 7); col, lay = dust(t, col, d); col = t.tone(col, 0.5, 0.25)
    t.done(col, t.less(r, t.math("ADD", r, t.math("ADD", t.mul(smudge, 0.12), t.mul(lay, 0.6)))), t.noise(t.at((9,) * 3), 1.0, 1, 0.5), 0.003, 0.2)


def wall(mat, mark="#3a352d"):
    t = W(mat); col = t.src("Base Color")
    low = t.height(0.1, 1.0); sc = t.mul(t.maprange(t.noise(t.at((9, 9, 34)), 1.0, 3, 0.7), 0.64, 0.74, 0, 1, smooth=True), t.patch(1.9, 0.48, 0.66, 3), low)
    col = t.mix(t.mul(sc, 0.35), col, mark); grime = t.mul(t.height(0.05, 0.5), 0.12); col = t.mix(grime, col, "#5c5140")
    dent = t.maprange(t.noise(t.at((5.5,) * 3), 1.0, 0, 0.5), 0.76, 0.80, 0, 1, smooth=True); col = t.tone(col, 0.55, 0.5)
    t.done(col, None, t.math("ADD", t.mul(t.noise(t.at((2.2,) * 3), 1.0, 1, 0.5), 1.0), t.mul(dent, -0.6, WEAR)), 0.006, 0.35)


def tile(mat, grime="#6a6150"):
    """Glazed tile and enamel: dull film, limescale streaks low down, dirt in the corners."""
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness")
    film = t.patch(2.4, 0.35, 0.7, 3); drip = t.mul(t.maprange(t.noise(t.at((26, 26, 1.6)), 1.0, 3, 0.6), 0.55, 0.75, 0, 1, smooth=True), t.patch(2.0, 0.42, 0.62, 5))
    col = t.mix(t.mul(drip, 0.16), col, "#D9D3C4"); col = t.mix(t.mul(t.corner(0.06), 0.5), col, grime); s = t.hairs(60, 0.012, (0.52, 0.64)); col = t.mix(t.mul(s, 0.25), col, "#C9C3B4")
    col, lay = dust(t, col, 0.06); col = t.tone(col, 0.5, 0.35); t.done(col, t.less(r, t.math("ADD", r, t.math("ADD", t.mul(film, 0.18), t.mul(drip, 0.2)))))


def stone(mat):
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness"); e = t.mul(t.edge(0.004), t.patch(12, 0.45, 0.62)); col = t.mix(t.mul(e, 0.6), col, "#A79F8E")
    for (x, y, z, rr, k) in ((2.62, 4.30, 0.915, 0.041, 0.35), (1.62, 4.36, 0.915, 0.041, 0.45), (1.30, 6.02, 0.915, 0.045, 0.35)):
        v = t.n("ShaderNodeVectorMath", operation="DISTANCE"); t.link(t.P, v.inputs[0]); v.inputs[1].default_value = (x, y, z); ring = t.maprange(t.math("ABSOLUTE", t.math("SUBTRACT", v.outputs["Value"], rr)), 0.0008, 0.0032, 1, 0, smooth=True); col = t.mix(t.mul(ring, t.patch(20, 0.3, 0.6, x), k), col, "#9A7B55")
    stain = t.patch(3.2, 0.52, 0.72, 9); col = t.mix(t.mul(stain, 0.10), col, "#B79F78"); s = t.hairs(60, 0.012, (0.5, 0.62)); col = t.mix(t.mul(s, 0.22), col, "#A89F8D"); col, lay = dust(t, col, 0.07); col = t.tone(col, 0.5, 0.25)
    t.done(col, t.less(r, t.math("ADD", r, t.mul(stain, 0.2))))


def steel(mat):
    """Brushed steel: finger smudges, fine scratches, shallow dings."""
    t = W(mat); col = t.src("Base Color"); r = t.src("Roughness"); sm = t.maprange(t.noise(t.at((7, 7, 5), warp=0.05), 1.0, 4, 0.6), 0.45, 0.7, 0, 1, smooth=True); s = t.hairs(130, 0.03, (0.45, 0.6)); col = t.mix(t.mul(s, 0.35), col, "#E8EAEA"); col = t.mix(t.mul(sm, 0.22), col, "#6f7170")
    ding = t.maprange(t.noise(t.at((6.5, 6.5, 6.5)), 1.0, 0, 0.5), 0.72, 0.80, 0, 1, smooth=True); col, lay = dust(t, col, 0.10); col = t.tone(col, 0.45, 0.2); t.done(col, t.less(r, t.math("ADD", r, t.mul(sm, 0.22))), t.math("SUBTRACT", 1.0, t.mul(ding, WEAR)), 0.004, 0.5)


def apply(M):
    for w in (M.walnut, M.slat, M.door):
        for m in w.values(): wood(m)
    wood(M.oak_plain); floor(M.floor)
    cloth(M.sofa, 0.014, 2.6); cloth(M.headboard, 0.006, 3.5); cloth(M.linen, 0.016, 3.2, 0.03, 0.1, (0.3, 0.6)); cloth(M.cotton, 0.014, 3.4, 0.02, 0.08, (0.3, 0.6))
    cloth(M.gold_velvet, 0.012, 4.2, 0.08, 0.2, (0.34, 0.62)); cloth(M.green_velvet, 0.012, 4.2, 0.08, 0.25, (0.34, 0.62)); cloth(M.green_knit, 0.008, 4, 0.08, 0.3)
    cloth(M.green_throw, 0.012, 4.5, 0.08, 0.25, (0.3, 0.6)); cloth(M.rug, 0.010, 1.0, -0.06, 0.0); cloth(M.towel_green, 0.010, 5, 0.06, 0.15); cloth(M.towel_gold, 0.010, 5, 0.06, 0.15); cloth(M.coir, 0.008, 3, -0.08, 0.4); cloth(M.wicker, 0.006, 6, 0.05, 0.1)
    for m in (M.brass, M.brass_brushed): brass(m)
    for m in (M.powder, M.plastic, M.gloss, M.green_paint, M.ceramic_charcoal, M.base, M.trim, M.alu, M.cabinet, M.steel_dark, M.iron): hard(m)
    hard(M.gold_paint, "#E3B04C", 0.04, 0.10)
    for m in (M.ceramic_cream, M.plate): hard(m, "#8a7f6b", 0.12, 0.25)
    for m in M.books: hard(m, "#D9D0BC", 0.25, 0.2)
    for m in (M.lemon, M.apple): hard(m, "#7a5a2a", 0.05, 0.35)
    for m in (M.green_wall, M.charcoal_wall, M.white_wall): wall(m)
    for m in (M.tile_green, M.tile_floor, M.enamel): tile(m)
    stone(M.quartz); steel(M.steel)


FLAT = {}          # the smooth shape each creased cushion started from, used to lay it out on the sheet in few pieces


def creased(sc):
    """Swap the smooth cushions for the ones that were blown up as cloth (folds.py)."""
    import os
    import numpy as np
    here = os.path.dirname(os.path.abspath(__file__))
    bpy.context.view_layer.update()
    for o in list(sc.objects):
        f = os.path.join(here, "folds", o.name + ".npz")
        if not os.path.exists(f):
            continue
        k = o.name.split(".")[-1]
        z = np.load(f)
        V = z["V"].astype(float)
        if k.startswith("Seat"): V[:, 2] *= .80; V[:, 0] *= .97; V[:, 1] *= .975
        if k.startswith("Back"): V[:, 0] *= .97; V = np.stack([V[:, 0], -V[:, 2] * .85, V[:, 1]], 1)
        if k == "Duvet": V[:, 2] = V[:, 2] * .62 - .012
        if k == "Cushion": V[:, 2] *= .72
        FLAT[o.name] = (o.matrix_world.copy(), z["R"] if not k.startswith("Back") else np.stack([z["R"][:, 0], -z["R"][:, 2], z["R"][:, 1]], 1), len(V))
        me = bpy.data.meshes.new(k + "Cloth"); me.from_pydata(V.tolist(), [], z["F"].tolist()); me.update()
        for p in me.polygons: p.use_smooth = True
        me.materials.append(o.data.materials[0]); o.modifiers.clear(); o.data = me
