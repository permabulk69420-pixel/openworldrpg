#!/usr/bin/env bash
# Rebuild the world from the models in kits/ and the textures in art/. `--draft` bakes quicker, rougher
# shadows. The models themselves come from tools/cards.py, tools/trees.py and tools/floor.py, in Blender.
# Needs Embree 4 (EMBREE points at it), and numpy, scipy, Pillow, OpenCV and fast-simplification.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${EMBREE:?Set EMBREE to an Embree 4 folder with include and lib}"
mkdir -p tools/cache
g++ -std=c++17 -O3 -march=native -ffast-math -fopenmp -fPIC -shared tools/native.cpp -I"$EMBREE/include" -L"$EMBREE/lib" -lembree4 -Wl,-rpath,"$EMBREE/lib" -o tools/cache/native.so
[ -f world/far/sky.png ] || python3 tools/sky.py
[ -f world/sound/brook.ogg ] || python3 tools/sounds.py
python3 tools/build.py "$@"
python3 tools/textures.py
godot --headless --xr-mode off --import
godot --headless --xr-mode off --script tools/pack.gd
