extends Node3D
## The mill's wheel. The stream pushes it round, a little unevenly.

const TURNS := -.055 # a second, the way the water runs

func _process(delta: float) -> void:
    rotate_x(TAU * TURNS * (1. + .12 * sin(rotation.x * 3.)) * delta)
