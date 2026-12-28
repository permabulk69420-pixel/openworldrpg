extends Node3D
## The horses. In Brodek two are loose in the paddock behind the stable and one stands saddled by the trough outside the inn.
## Before the walled town three are for sale, in the yard behind the stable there, and one stands saddled in front of it.

const Horse := preload("horse.gd")
const FIELD := [Vector2(62, 332), Vector2(112, 333), Vector2(112, 386), Vector2(66, 379)] # a good way in from the fence
const YARD := [Vector2(100.5, 1364.5), Vector2(119.5, 1367.4), Vector2(121, 1378.2), Vector2(100.5, 1376.4)]
# Where, which way he looks, his coat, how big, is he saddled, and where he may go.
const ALL := [[Vector2(76, 366), 2.2, Vector3(.66, .60, .60), 1.03, false, FIELD], [Vector2(88, 358), -.7, Vector3(1.22, 1.16, 1.04), .97, false, FIELD], [Vector2(-82.3, 384.3), PI / 2. - .1, Vector3(.92, .87, .85), 1., true, []],
    [Vector2(106, 1370), .8, Vector3(.42, .38, .38), 1.05, false, YARD], [Vector2(112, 1373), 2.6, Vector3(1.05, .84, .66), 1., false, YARD], [Vector2(117, 1371), -1.2, Vector3(1.3, 1.27, 1.2), .98, false, YARD], [Vector2(86.6, 1371.4), PI, Vector3(.78, .70, .68), 1.02, true, []]]

@export var world: Node3D
@export var head: Node3D
@export var ride: Node3D

func _ready() -> void:
    add_to_group(&"wild")
    if not world.is_node_ready():
        await world.ready
    for one: Array in ALL:
        var h := Horse.new()
        h.world = world
        h.player = head
        h.field = PackedVector2Array(one[5])
        add_child(h)
        h.position = Vector3(one[0].x, 0, one[0].y)
        h.rotation.y = one[1]
        h.setup(one[2], one[4], one[3])
        if ride:
            h.hoof.connect(ride.trod)

## Something came down here with a noise.
func startle(where: Vector3, reach: float) -> void:
    for h: Node3D in get_children():
        if h.global_position.distance_to(where) < reach:
            h.startle()
