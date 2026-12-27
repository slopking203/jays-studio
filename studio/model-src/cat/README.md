# The cat

`../../cat.js` is the whole cat: skeleton, poses, walking, jumping, where it rests, and how it is drawn.
The page only calls `StudioCat.add(...)` and `tick(dt)`.

- **Color:** the `LOOK` list at the top of `cat.js` (orange, stripes, cream, nose, eyes). No rebuild needed.
- **Resting spots:** the `SPOTS` list in `cat.js`. Raised spots say where to jump up from and down to.
- **After moving furniture or changing the light:** `./build.sh room`, so it knows where it can walk and how it is lit.
- **After changing the body (`shape.py`), the coat (`coat.py`) or a resting pose:** `./build.sh`.

The model, coat and movement were made from scratch for this studio. Nothing in it comes from anyone else's model.
