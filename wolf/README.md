# Timber wolf

Open `res://wolf/test.tscn` in Godot 4.7 and press **F6** for the practice encounter. The game's normal start, world files and quests are unchanged.

[Watch the encounter](source/encounter.mp4) in the clearing. The preview uses staged cameras, slowed leaps and simulated inputs. The growls, impacts and woodland ambience are mixed from the game assets.

## Surviving the leap

The wolf fixes its direction as it crouches and growls. You have **0.88 seconds** before takeoff. Step to the side or put the shield across the path of its jaws. It stays exposed for 1.45 seconds after landing or 1.84 seconds after a block. Turn to face it, close the distance if you dodged, and swing down through the head, neck or body. Two solid cuts finish it.

- **Quest** — The practice sword starts in your right hand and the round shield in your left. Face the shield toward the snout around waist height. A low or edge-on shield leaves you open. Use the stick to sidestep or move within your play space. No additional buttons are required.
- **Desktop** — Use WASD and mouse look. Hold right click to guard. Look down at the wolf and left click to cut. Escape releases the mouse.
- **Practice** — A bite darkens the edges of your view. A new wolf appears five seconds after a win or three seconds after the third bite. The scene never resets your camera.

## Using the enemy in a quest

Place `res://wolf/wolf.tscn` on clear walkable ground, feet at the origin, facing local −Z. This enemy pursues by line of sight and checks walls during the leap. Give it an open approach with room to back up. It does not plan routes around buildings. The practice clearing, shield and reset logic are separate.

Assign these exported properties on the wolf in the Inspector.

| Property | Example in the game |
| --- | --- |
| `player` | `Main/Player` |
| `head` | `Main/Player/Origin/Head` for room-scale dodges |
| `world` | `Main/World` for local sun, sky and lamp light |
| `combat` | `Main/Combat` for the held blade, hit flash and book pause |
| `sword` | Leave empty when using Combat. For a standalone sword, put the origin at the grip and point local +Y along the blade. |
| `shield` | Optional tracked shield centre. Face local −Z outwards. Hide it while unequipped. The default radius is 0.326 m. |

Start with `active` off if the quest decides when the wolf wakes. Tune `vitality` and `notice_distance` per instance. Connect `bitten` to player damage and `defeated` to quest progress. The latter fires once at the start of the fall. Leave the body in place for at least 1.1 seconds to show the full animation. Other signals include `committed(direction)`, `blocked`, `missed` and `wounded(remaining)`.

The wolf exposes animated hit capsules through the hunting bow's `beast` group interface. A fast headshot kills it. This branch predates the hunting changes on main. That version of `combat/archery.gd` still labels beast hits as deer in the hit message. The wolf has no harvesting or loot rules.

## Assets and checks

The original mesh has 27,112 triangles at full detail, one compressed 2K atlas, and 25 bones. Keep `timber.glb` next to `timber.jpg`. The nine in-place clips are idle, stalk, run, crouch, pounce, recover, parry, hurt and fall. The script moves the wolf and samples its animated jaws and body each physics tick.

Run these commands from the repository root after import.

```sh
godot --headless --xr-mode off --fixed-fps 72 --script wolf/check.gd
godot --xr-mode off wolf/test.tscn
```

The automated checks simulate both tracked controllers, the encounter, the game's held blade and the bow interface. Headset tracking, haptics and frame time still need a Quest 3.

The generated assets are ready to use. For optional regeneration, install NumPy, SciPy, Pillow, scikit-image, fast-simplification, xatlas and embreex in Python 3.12. Run `python3 wolf/source/build.py` to rebuild the model and coat, or `python3 wolf/source/growl.py` for the warning sound. The source folder is excluded from Godot imports.
