#!/usr/bin/env bash
# Rebuild the world from the models in kits/ and the textures in art/. `--draft` bakes quicker, rougher
# shadows and `--part x0 z0 x1 z1` does only those chunks. The models themselves come from Blender: the forest from
# tools/cards.py, trees.py, floor.py and grass.py, the town from houses.py, works.py, props.py, leaves.py, green.py and people.py.
# The book comes from book_model.py, things.py and book_art.py, in that order.
# Needs Embree 4 (EMBREE points at it), and numpy, scipy, Pillow, OpenCV and fast-simplification.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${EMBREE:?Set EMBREE to an Embree 4 folder with include and lib}"
mkdir -p tools/cache
g++ -std=c++17 -O3 -march=native -ffast-math -fopenmp -fPIC -shared tools/native.cpp -I"$EMBREE/include" -L"$EMBREE/lib" -lembree4 -Wl,-rpath,"$EMBREE/lib" -o tools/cache/native.so
[ -f world/sky/noon.webp ] || python3 tools/sky.py
[ -f world/sky/stars.json ] || python3 tools/stars.py
[ -f world/sound/brook.ogg ] || python3 tools/sounds.py
[ -f world/sound/bell.wav ] || python3 tools/voices.py
[ -f art/painted.png ] || python3 tools/painted.py
[ -f art/town_paint.webp ] || python3 tools/surfaces.py
python3 tools/build.py "$@"
[ -f tools/cache/book/light_left.npy ] && python3 tools/book_map.py # the map in the book follows the town
python3 tools/textures.py
godot --headless --xr-mode off --import
godot --headless --xr-mode off --script tools/pack.gd
