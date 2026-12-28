# How the apartment model is made

The 1-bedroom in `/studio/` is a baked model: light, shadows, wear and color grade are painted into picture sheets once,
so the page only has to show them. All sizes are real, in metres.

1. `pip install bpy numpy pillow` (Blender as a Python module, 5.x) and `npm i meshoptimizer@0.18.1`.
2. `plan.py` holds the floor plan. `rooms.py` builds walls, doors, windows, kitchen and bathroom, `furniture.py` everything
   that stands in them, `build.py` the materials and the light. `python build.py --view living,bed --wear 1` renders a quick look.
3. `wear.py` adds the scratches, dents, dust, stains and worn edges, by material and by how each thing is used. The creases in
   cushions and bedding are simulated cloth: `python folds.py` makes them again into `folds/`.
4. `python bake.py --stage prep`, then `--stage bake` (about an hour), then `--stage export`.
5. `python compose.py web` cleans the light, applies the grade (`grade.py`) and writes the sheets, Full and half-size Lite.
- `repaint.py`: paints one material again without baking the whole room, e.g. `python repaint.py Brass 64 tbig`, then `compose.py web tbig`.
6. `node pack.js web/plain web/model` shrinks the models. Copy `web/model/*` and `web/meta.json` into `../model/`.
7. After moving furniture or changing the light, `cat/build.sh room`, so the cat knows where it can walk and how it is lit.
   If the grade changes, change `tone()` in `../cat.js` to match.

Each room is its own model (`living`, `bedroom`, `bath`) with its own sheets (first letter l, b or t), so the page can load the
living side first. `door-bedroom.webp` and `door-bath.webp` stand in the doorways until those rooms arrive.

Hairline scratches, specks of dust and the grain of wood and cloth are too fine for the sheets. The page draws those itself: see
`DETAIL` and `WORN` in `../index.html`. Every corner of the model carries a number (`_detail`, set in `bake.py`) saying what it is made of.

Reflections are drawn live by the page, not baked: see `reflections` and `keeping the mirrors up to date` in `../index.html`. If a
counter or the TV moves, change its height or wall in `FLAT` and `rLevel` there. Brass is material 15 in `DETAIL` and stays almost clean.
