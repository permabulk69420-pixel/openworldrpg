extends Node3D
## Stones that have stopped falling. They drift round the old runestone, a little out of step.

var stones: Array[Node] = []

func _ready() -> void:
    stones = get_children()

func _process(delta: float) -> void:
    var eye := get_viewport().get_camera_3d()
    if not eye or eye.global_position.distance_squared_to(global_position) > 3600.:
        return
    var t := Time.get_ticks_msec() * .001
    rotate_y(delta * .11)
    for i in stones.size():
        var s: Node3D = stones[i]
        s.position.y = s.get_meta("high") + .11 * sin(t * (.45 + .07 * i) + i * 2.1)
        s.rotate(s.get_meta("spin"), delta * .3)
