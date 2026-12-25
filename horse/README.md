# Bay riding horse

Open `res://horse/test.tscn` in Godot 4.7 and press F6 to run just the paddock. The project still starts in Brodek when run normally. This scene reuses the existing player, tracked hands, terrain textures, sky, trees and rails. It never loads or writes the world chunks.

## Ride

- **Quest** — Walk up beside the saddle, reach for the leather and squeeze either grip. Keep holding it as you mount. The near rein comes into your hand. Squeeze the other grip for the second rein.
- **Set off** — Bring your hands back close to your waist once so the horse stands still while you settle in. Reach forward gradually for walk, trot, canter and gallop. Draw both hands back to slow down.
- **Turn** — Pull the left rein toward you for a left turn, or the right for a right turn. With one hand on the reins, guide it sideways.
- **Dismount** — Release both grips. The horse slows to a stop and checks for clear ground on either side. If both sides are blocked, squeeze again to ride clear.
- **Desktop** — Approach with WASD and look at the saddle. From beside it hold the left mouse button. Once seated, drag forward or back to set speed and sideways to steer. Drag back toward the centre to straighten up. Release to dismount.

The rider follows the horse's heading and smoothed ground height. The horse can pitch and bank independently. Headset tracking stays live. A brief tracking dropout brakes the horse without immediately dropping the rider.

## Scene and assets

- `horse.tscn` contains the moving body, collision, terrain sampling and animation driver. `ride.gd` binds it to the walking player in `test.tscn`. World geometry uses collision layer 1, the player layer 2 and the horse layer 4 (mask value 8).
- Keep `courser.glb` next to its external 2048 × 2048 atlas, `bay.jpg`. The withers are about 1.55 m high. The full detail mesh has 26,826 triangles in the horse and 10,936 in the four pieces of tack. Godot generates lower detail levels on import.
- The 38 bones include the jaw, ears, tail, hoof chains, bit and rein controls. The seven clips are in place. The horse grazes after 12 seconds unattended. Call `rear()` on a stationary unmounted horse to play the one-shot rear. There is no button for it.
- The [silent preview](source/ride.mp4) uses staged cameras in the test scene. Its rider shot uses simulated hand positions.

## Checks

From the repository root, after importing the Godot project, run

```sh
godot --headless --xr-mode off --fixed-fps 72 --script horse/check.gd
```

Check for a zero exit code, a final zero failure count and no script errors. The test simulates hand input, checks the mounted camera on a tilted test floor and sends desktop mouse events. Headset tracking, comfort and frame time need a Quest 3.

## Optional asset authoring

The prebuilt GLB and texture are ready to use. To regenerate just those two files, use Python 3.12 with NumPy, SciPy, Pillow, scikit-image, fast-simplification, xatlas and embreex installed, then run

```sh
python3 horse/source/build.py
```

The generator uses metres, with right, up and forward axes. It flips the last axis for glTF. The body comes from `sculpt.py`, the texture from `coat.py`, the bind pose and motion from `rig.py`, and the fittings from `build.py`. `model.py` bakes ambient occlusion into vertex colours and writes the skinned meshes and animation tracks. The source directory is excluded from Godot imports.
