extends Node3D
## The horses of the town: two loose in the paddock behind the stable, and one saddled by the trough outside the inn.

const Horse := preload("horse.gd")
const FIELD := [Vector2(62, 332), Vector2(112, 333), Vector2(112, 386), Vector2(66, 379)] # a good way in from the fence
# Where, which way he looks, his coat, how big, and is he saddled.
const ALL := [[Vector2(76, 366), 2.2, Vector3(.66, .60, .60), 1.03, false], [Vector2(88, 358), -.7, Vector3(1.22, 1.16, 1.04), .97, false], [Vector2(-82.3, 384.3), PI / 2. - .1, Vector3(.92, .87, .85), 1., true]]

@export var world: Node3D
@export var head: Node3D

func _ready() -> void:
    add_to_group(&"wild")
    if not world.is_node_ready():
        await world.ready
    for one: Array in ALL:
        var h := Horse.new()
        h.world = world
        h.player = head
        if not one[4]:
            h.field = PackedVector2Array(FIELD)
        add_child(h)
        h.position = Vector3(one[0].x, 0, one[0].y)
        h.rotation.y = one[1]
        h.setup(one[2], one[4], one[3])

## Something came down here with a noise.
func startle(where: Vector3, reach: float) -> void:
    for h: Node3D in get_children():
        if h.global_position.distance_to(where) < reach:
            h.startle()
