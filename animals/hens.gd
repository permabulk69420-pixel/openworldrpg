extends Node3D
## Brodek's hens, in front of three of its hen houses.

const Hen := preload("hen.gd")
# Where a house is, which way its door looks, and how many live there.
const HOUSES := [[Vector2(-104, 431), PI / 2., 3], [Vector2(-46, 301), PI / 2., 2], [Vector2(-13, 324), PI, 2]]
const COATS := [Vector3(1., 1., 1.), Vector3(.66, .60, .58), Vector3(1.22, 1.16, 1.06), Vector3(.84, .82, .80)]

@export var world: Node3D
@export var head: Node3D

func _ready() -> void:
    add_to_group(&"wild")
    if not world.is_node_ready():
        await world.ready
    var luck := RandomNumberGenerator.new()
    luck.seed = 4
    for house: Array in HOUSES:
        var out := Vector2(sin(house[1]), cos(house[1]))
        for i: int in house[2]:
            var h := Hen.new()
            h.world = world
            h.player = head
            h.door = house[0] + out * 1.15
            h.yard = house[0] + out * 3.2
            add_child(h)
            h.position = Vector3(h.door.x, 0, h.door.y)
            h.rotation.y = luck.randf() * TAU
            h.setup(COATS[get_child_count() % COATS.size()], luck.randf_range(.92, 1.06))

## Something came down here with a noise.
func startle(where: Vector3, reach: float) -> void:
    for h: Node3D in get_children():
        if h.global_position.distance_to(where) < reach:
            h.startle()
