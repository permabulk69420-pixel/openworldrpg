extends "res://people/person.gd"
## Somebody who sits or stands in a room and keeps doing one thing or another.

var habit := "idle" # a clip, or several with commas
var wait := 0.

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    for clip in clips.get_animation_list():
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    # What the seat hides is not worth a shadow of its own.
    shadow.visible = false
    solid.get_child(0).disabled = habit != "idle" and not habit.begins_with("wipe")
    play(habit.get_slice(",", 0), randf() * 5.)

func settle(_floor := 0.) -> bool:
    return true

func act(delta: float) -> void:
    wait -= delta
    if wait > 0. or not habit.contains(","):
        return
    wait = randf_range(12., 26.)
    play(habit.get_slice(",", randi() % habit.get_slice_count(",")))
