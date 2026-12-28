extends "res://people/camp.gd"
## Beside the path past the glade: the two boxes of iron that Bohdan took off his cart to make room for you, and the man who
## has found them. He kneels with his back to the path and goes through them. He is alone, he is no great fighter, and once
## he is dead or has run off nobody takes his place. The iron is there either way.

const Growth := preload("res://world/growth.gd")
const PLACE := Vector3(5.6, 1.75, -13.)
const TURN := -PI / 4. # which way the boxes look: their front is to the path
# From the box that stands, with its front to +z: the bars, by their middle and which way they point.
const BARS := [[Vector3(-.266, .257, -.007), Vector3(-.45, .87, -.25)], [Vector3(.232, .306, .012), Vector3(.10, .02, 1.)], [Vector3(.70, .020, .30), Vector3(.62, .01, .50)], [Vector3(.36, .016, .47), Vector3(-.80, 0, .42)]]
# The dark beneath what stands there: where, which way, how long and how wide.
const DARK := [[Vector2(0, -.02), 6., 1.0, .78], [Vector2(.80, 0), -24., .98, .66], [Vector2(1.34, .52), 38., .92, .62]]
const WALL := .024

var set_ := Node3D.new()
var paint := ShaderMaterial.new()
var next_look := 0.

func _init() -> void:
    crew = [["bandit_d", _turned(Vector2(-.02, .63)), PI + TURN, "search"]]
    around = [[_turned(Vector2.ZERO), .42], [_turned(Vector2(.80, 0)), .42]]
    purse = Vector2i(2, 5)
    days = 1 << 30
    patience = 2.4

static func _turned(p: Vector2) -> Vector2:
    return p.rotated(-TURN)

func _lies() -> Vector3:
    return PLACE

func _build() -> void:
    add_child(set_)
    set_.visible = false
    set_.rotation.y = TURN
    var boxes: Node3D = load("res://people/boxes.glb").instantiate()
    set_.add_child(boxes)
    paint.shader = preload("res://things/thing.gdshader")
    paint.set_shader_parameter("albedo", load("res://people/boxes_albedo.jpg"))
    paint.set_shader_parameter("shine", .05)
    for mesh: MeshInstance3D in boxes.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = paint
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 75.
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_custom_data = true
    var quad := PlaneMesh.new()
    quad.size = Vector2.ONE
    many.mesh = quad
    many.instance_count = DARK.size()
    for i in DARK.size():
        var d: Array = DARK[i]
        many.set_instance_transform(i, Transform3D(Basis(Vector3.UP, deg_to_rad(d[1])) * Basis.from_scale(Vector3(d[2], 1., d[3])), Vector3(d[0].x, .022, d[0].y)))
        many.set_instance_custom_data(i, Color(.8, 0, 0, 0))
    Growth.both(many)
    var under := MultiMeshInstance3D.new()
    under.multimesh = many
    var dark_ := ShaderMaterial.new()
    dark_.shader = preload("res://things/under.gdshader")
    under.material_override = dark_
    under.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    under.visibility_range_end = 30.
    set_.add_child(under)
    # What arrows and things that are thrown meet: the boards of each box.
    var solid := StaticBody3D.new()
    set_.add_child(solid)
    for box: Transform3D in [Transform3D(Basis(Vector3.UP, deg_to_rad(-6.)), Vector3.ZERO),
            Transform3D(Basis(Vector3.UP, deg_to_rad(24.)), Vector3(.80, 0, .02)) * Transform3D(Basis(Vector3.RIGHT, PI / 2.), Vector3(0, .179, -.145))]:
        for w: Array in [[Vector3(.60, .03, .34), Vector3(0, .035, 0)], [Vector3(.62, .28, WALL), Vector3(0, .15, .163)], [Vector3(.62, .28, WALL), Vector3(0, .15, -.163)],
                [Vector3(WALL, .28, .34), Vector3(.298, .15, 0)], [Vector3(WALL, .28, .34), Vector3(-.298, .15, 0)]]:
            var shape := CollisionShape3D.new()
            var b := BoxShape3D.new()
            b.size = w[0]
            shape.shape = b
            solid.add_child(shape)
            shape.transform = box * Transform3D(Basis.IDENTITY, w[1])

func glow_on(_p: Vector3) -> Vector3:
    return Vector3.ZERO

func _process(delta: float) -> void:
    super(delta)
    next_look -= delta
    if laid and next_look < 0. and head.global_position.distance_to(global_position) < 90.:
        next_look = 1.
        var light: Vector3 = world.light_at(global_position + Vector3.UP * .3)
        paint.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))

## The ground is there now, and it slopes a little.
func _lay() -> void:
    laid = true
    var h := func(p: Vector2) -> float:
        return world.height_at(global_position.x + p.x, global_position.z + p.y)
    var mid := _turned(Vector2(.45, .1))
    var up := Vector3(h.call(mid - Vector2(.7, 0)) - h.call(mid + Vector2(.7, 0)), 1.4, h.call(mid - Vector2(0, .7)) - h.call(mid + Vector2(0, .7))).normalized()
    var x := (Basis(Vector3.UP, TURN).x - up * up.dot(Basis(Vector3.UP, TURN).x)).normalized()
    # As high as the ground is in the middle of it all.
    var y: float = h.call(mid) + (up.x * mid.x + up.z * mid.y) / up.y
    set_.global_transform = Transform3D(Basis(x, up, x.cross(up)), Vector3(global_position.x, y - .008, global_position.z))
    set_.visible = true
    for b: Array in BARS:
        var long: Vector3 = (b[1] as Vector3).normalized()
        var flat := Vector3.UP if absf(long.y) < .7 else Vector3.RIGHT
        var side := long.cross(flat).normalized()
        things.stand(&"iron", set_.global_transform * Transform3D(Basis(side, long, side.cross(long)), b[0]))
