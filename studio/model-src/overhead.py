"""Overhead lighting: ceiling lights lead in every room, daylight and lamps step back.  Called once from build.build_all(), after lighting().
   Everything about it is in the tables below. Names start with Living, Bedroom or Bath, so each fitting lands on its own room's sheet and model."""
import math

import bpy
from mathutils import Vector

from furniture import no_shadow, point_light
from lib import add_obj, cyl, m_emit, piece, torus
from plan import H

SUN, SKY, WORLD = .30, .36, .5                                        # daylight that stays, as a share of what lighting() sets
LAMPS = {"ArcLamp": .40, "SofaConsole": .5, "Nightstand": .5, "BathLight": .5, "Pendant0": 1.15, "Pendant1": 1.15}      # table and floor lamps drop to an accent; the island pendants hang overhead, so they stay strong
WARM = (1.0, .87, .71)
# name: (x, y, watts)      charcoal can lights, gold inside, throwing a pool of light straight down
CANS = {"LivingCan0": (.98, .90, 90), "LivingCan1": (.98, 3.10, 90), "LivingCan2": (2.80, .80, 80), "LivingCan3": (2.80, 3.20, 80), "LivingCan4": (4.80, 1.00, 95), "LivingCan5": (4.80, 3.00, 95),
        "LivingCan6": (1.15, 5.42, 90), "LivingCan7": (3.62, 5.42, 90),
        "BedroomCan0": (6.50, 1.15, 70), "BedroomCan1": (6.75, 3.05, 65), "BedroomCan2": (9.10, 0.90, 55), "BedroomCan3": (9.10, 2.95, 55), "BathCan0": (7.45, 6.00, 50)}
# name: (x, y, radius, watts)      round flush lights, a gold rim with a glowing face: the main light of each room
DISCS = {"LivingDisc0": (2.80, 2.00, .30, 90), "LivingDisc1": (2.38, 5.25, .22, 60), "LivingDisc2": (4.87, 5.25, .18, 40), "BedroomDisc": (7.70, 1.98, .26, 60), "BathDisc": (7.00, 5.05, .20, 30)}
OLD = ("LivingCeilA", "LivingCeilB", "BedroomCeil", "BathCeil")       # the small discs from rooms.entry()


def down(p, name, loc, watts, cone, blend, radius):
    L = bpy.data.lights.new(name, "SPOT"); L.energy = watts; L.color = WARM; L.spot_size = math.radians(cone); L.spot_blend = blend; L.shadow_soft_size = radius
    return add_obj(p, name, L, loc=loc)                               # a spot points straight down by itself


def apply(sc, M):
    for o in list(sc.objects):
        if o.name.split(".")[0] in OLD: bpy.data.objects.remove(o, do_unlink=True)
    for o in sc.objects:
        if o.type != "LIGHT": continue
        k = o.name.split(".")[0]; o.data.energy *= SUN if k == "Sun" else SKY if k[:3] == "Sky" else LAMPS.get(k, 1)
    next(n for n in sc.world.node_tree.nodes if n.bl_idname == "ShaderNodeBackground").inputs["Strength"].default_value *= WORLD
    lens = m_emit("Globe Lens", "#FFE9C8", 12.0)
    for n, (x, y, w) in CANS.items():
        q = piece(n, (x, y, H)); cyl(q, "Body", (0, 0, -.115), (0, 0, 0), .050, M.powder, seg=28, cap=False); torus(q, "Rim", .046, .0045, M.brass, loc=(0, 0, -.115), rot=(math.pi / 2, 0, 0), seg=28, tube=8)
        cyl(q, "Cup", (0, 0, -.114), (0, 0, -.092), .043, M.brass, r2=.036, seg=28, cap=False); no_shadow(cyl(q, "Lens", (0, 0, -.101), (0, 0, -.095), .037, lens, seg=24)); down(q, "Beam", (0, 0, -.125), w, 104, .6, .04)
    for n, (x, y, r, w) in DISCS.items():
        q = piece(n, (x, y, H)); cyl(q, "Rim", (0, 0, -.050), (0, 0, 0), r + .014, M.brass, seg=48); no_shadow(cyl(q, "Glass", (0, 0, -.074), (0, 0, -.048), r, M.glow, r2=r * .9, seg=48)); point_light(q, "Glow", (0, 0, -.20), w, color=WARM, radius=.14)
