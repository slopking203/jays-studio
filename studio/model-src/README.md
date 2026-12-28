# How the apartment model is made

The 1-bedroom in `/studio/` is a baked model: light, shadows, wear and color grade are painted into picture sheets once,
so the page only has to show them. All sizes are real, in metres.

1. `pip install bpy numpy pillow` (Blender as a Python module, 5.x) and `npm i meshoptimizer@0.18.1`.
2. `plan.py` holds the floor plan. `rooms.py` builds walls, doors, windows, kitchen and bathroom, `furniture.py` everything
   that stands in them, `build.py` the materials and the light. `python build.py --view living,bed --wear 1` renders a quick look.
   Most of the furniture, the plants and the small things are real models: `python real.py fetch` downloads them into `real/` (not kept in
   the repo), and `real.py` says which simple piece each one replaces (`GONE`) and where it stands (`apply`). `REAL=0 python build.py ...` shows the
   room without them. They are all by [Poly Haven](https://polyhaven.com), CC0, in the web-sized copies from
   [real-3d-models](https://github.com/ChrisWu132/real-3d-models). Leaves are cut along their outline, since the sheets have no see-through.
   The living room's real furniture has a sheet of its own, `lreal`.
3. `wear.py` adds the scratches, dents, dust, stains and worn edges, by material and by how each thing is used. The creases in
   cushions and bedding are simulated cloth: `python folds.py` makes them again into `folds/`.
   Blankets, pillows and towels then come to rest on the real furniture: `python settle.py bed.pillows bed.duvet bed.throw bed.cushions
   sofa bench dish hand curtain towels tote pouf` drops each one as cloth (`phys.py`: gravity, contact, friction, layers that don't pass
   through each other) and saves its resting shape in `settled/`. What gets dropped where is in `settle_jobs.py`; `rest.py` puts the shapes
   in the room and leaves out cloth nobody can see. This runs here, never on the page. Run it again after moving what they lie on.
   `overhead.py` holds the ceiling lights and how far daylight and lamps step back. `WEAR` in `wear.py` says how worn everything looks.
4. `python bake.py --stage prep`, then `--stage bake` (about an hour), then `--stage export`. Run `python art.py web` after every prep (arcade sign and laptop picture).
   Then `python touch.py web` puts right three small things the bake gets wrong (chessboard, hanging globes, wine bottles). Once per bake.
   Don't run `--stage prep` again between a bake and its export: some sheets come out packed in another order, and the pictures no longer fit.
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

The view out of the windows is painted by the page too, not baked and not a photo: see `the view out of the windows` in `../index.html`
(sky, far hills, a row of houses, a row of garden trees and the lawn below). Its sun stands where `SUN` in `build.py` shines from, so the
bright sky lines up with the sun patches on the floor: if `SUN` changes, change `SUN` in that block to match. The soft halos round the
windows, the neon sign and the ring light are in `glow`; they find the windows, `NeonPlay` and the phone from `meta.json`, so they follow
those if they move.
