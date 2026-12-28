#!/bin/sh
# makes everything the cat needs in ../../model.  First: pip install bpy numpy scipy scikit-image pillow; npm i three@0.128.0 meshoptimizer@0.18.1
set -e
cd "$(dirname "$0")"; mkdir -p work; export PYTHONPATH=.
python3 mesh.py                                   # the body as a surface (shape.py)
python3 lowpoly.py full; python3 lowpoly.py lite  # two weights of it, with bones (rig.py)
python3 coat.py full 1024 72; python3 coat.py lite 512 72
node poses.js && python3 pack.py && node pack.js ../../model
if [ "$1" = room ]; then python3 room_maps.py maps; python3 room_maps.py light; cp ../web/model/cat-room.* ../../model/; fi   # after moving furniture or light
