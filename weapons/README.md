# One-handed arming sword and round shield

![The two starter weapons rendered in Godot](source/pair.jpg)

[Watch the Godot preview](source/inspect.mp4) for the hilt, the back of the shield and a first-person view with simulated wrist movement. The preview and Python sources are excluded from Godot imports.

Open `res://wolf/test.tscn` and press **F6** to fight with this set. The sword starts in the right hand and the shield in the left. On desktop, left click cuts and holding right click raises the shield. This scene equips both items directly. The town, practice rack and inventory are unchanged.

## Using the assets

Copy the `weapons/` folder into the same project. Instance the two scenes to get the material, grip markers and tracking script. Both use the existing hand rig, combat tuning and world lighting.

| Scene | Local coordinates in metres | Full detail |
| --- | --- | --- |
| `res://weapons/sword.tscn` | Origin at the main hand, blade along +Y, leading edge +X. The Tip marker at 0.885 matches `combat/blade.gd`. | 9,364 triangles |
| `res://weapons/shield.tscn` | Origin at board centre, outward face −Z, 0.326 radius. The handle is 0.080 behind the board along +Z. | 17,524 triangles |

The Grip markers use +X through the knuckles and +Y towards the thumb. Both leather grips have a diameter of 35.6 mm. The script uses the avatar's measured sword grasp for either hand. The shield marker turns the knuckles towards the boss.

For tracked equipment call `track(hands, side)` before contact checks in physics, then `fit_hand(hands, side)` after the Hands node processes each rendered frame. Side 0 is left and 1 is right. Keep each hand assigned to one item. Release its grasp when unequipping. To drive the sword with a simulated blade, set the sword root to the blade pose and call only `fit_hand`. Pass the two scene roots to the wolf's sword and shield properties. The actor handles contacts.

## Checks and source

Run from the project root after Godot 4.7 imports the project.

```sh
godot --headless --xr-mode off --script weapons/check.gd
godot --headless --xr-mode off --fixed-fps 72 --script wolf/check.gd
```

Each weapon uses one opaque surface. Both share a 2048 × 2048 colour atlas and a second map holding tangent normal XY and roughness. UV2 carries metal coverage and occlusion. The shader uses the world's sun, sky, ground and local light values for highlights.

For optional regeneration, install NumPy, SciPy and Pillow in Python 3.12 and run `python3 weapons/source/build.py` for the mesh files and `python3 weapons/source/finish.py` for the textures. All geometry, wear, grain and paint are generated locally.
