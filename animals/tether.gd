extends Node3D
## A post with a horse tied to it. The knot is one that comes open when its loop is pulled: take the loop in a hand and draw
## it towards you. After that the rope hangs from her head and trails on the ground, until somebody is up.
## tools/tether.py is what it is made of.

const Growth := preload("res://world/growth.gd")
const GRIPS := preload("res://player/hands/grips.gd").GRIPS
const KNOT := 1.02 # how high it is on the post
const LOOP := Vector3(.020, -.085, .097) # the middle of what one takes hold of, from the knot
const LEAVES := Vector3(-.012, .010, .078) # and where the rope comes out of it
const JAW := Vector3(0, -.115, .085) # where it goes to on her, from the bone of the jaw, along her
const NEAR := .16
const OPENS := .20 # so far the loop has to be drawn
const LONG := 2.05 # the rope
const PARTS := 16
const THICK := .0105
const SEEN := 28.

var world: Node3D
var head: Node3D
var carry: Node3D
var combat: Node3D
var hands: Node3D
var doors: Node3D
var horse: Node3D
var tied := true
var held := -1 # the hand that has the loop, or then the end of the rope
var near: Array[bool] = [false, false]
var knot: MeshInstance3D
var paint := ShaderMaterial.new()
var hemp := ShaderMaterial.new()
var pieces := MultiMeshInstance3D.new()
var now := PackedVector3Array() # the rope from the post to her,
var was := PackedVector3Array() # and a moment ago
var jaw := -1
var next_light := 0.
signal opened

func _ready() -> void:
    process_priority = 13 # after what is held, before the riding
    var set_: Node3D = preload("tether.glb").instantiate()
    add_child(set_)
    paint.shader = preload("res://things/thing.gdshader")
    paint.set_shader_parameter("albedo", preload("tether_albedo.jpg"))
    paint.set_shader_parameter("shine", .04)
    for m: MeshInstance3D in set_.find_children("*", "MeshInstance3D", true, false):
        m.material_override = paint
        m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        m.visibility_range_end = 70.
    knot = set_.get_node("knot")
    knot.position.y = KNOT
    var solid := StaticBody3D.new()
    var shape := CollisionShape3D.new()
    var round_ := CylinderShape3D.new()
    round_.radius = .055
    round_.height = 1.2
    shape.shape = round_
    shape.position.y = .6
    solid.add_child(shape)
    add_child(solid)
    hemp.shader = preload("rope.gdshader")
    hemp.set_shader_parameter("albedo", preload("rope.png"))
    var tube := CylinderMesh.new()
    tube.top_radius = THICK
    tube.bottom_radius = THICK
    tube.height = 1.
    tube.radial_segments = 6
    tube.rings = 0
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_custom_data = true # growth.gd writes there
    many.mesh = tube
    many.instance_count = PARTS + 1
    pieces.multimesh = many
    pieces.material_override = hemp
    pieces.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    pieces.top_level = true
    add_child(pieces)
    jaw = horse.rig.find_bone("Jaw")
    tie()

func tie() -> void:
    tied = true
    held = -1
    knot.visible = true
    pieces.visible = true
    now.clear()

## Where the rope is made fast to her.
func _at_her() -> Vector3:
    var p: Vector3 = (horse.rig.global_transform * horse.rig.get_bone_global_pose(jaw)).origin
    return p + Vector3(sin(horse.global_rotation.y), 0, cos(horse.global_rotation.y)) * JAW.z + Vector3.UP * JAW.y

func _loop() -> Vector3:
    return knot.global_transform * LOOP

func _process(delta: float) -> void:
    var far := global_position.distance_to(head.global_position)
    if held >= 0 and (not carry.closed[held] or carry.holds[held] != &"rope"):
        if carry.holds[held] == &"rope":
            carry.holds[held] = &""
        held = -1
    if held >= 0:
        hands.grasp[held] = GRIPS["left" if held == 0 else "right"].bunch.bends
        if tied and carry.at(held).distance_to(_loop()) > OPENS:
            _comes_open()
    elif tied and far < 4.:
        _look()
    if horse.ridden:
        pieces.visible = false # over her neck, out of the way
        return
    if not pieces.visible or horse.away > SEEN and far > SEEN:
        return
    next_light -= delta
    if next_light < 0.:
        next_light = .3
        var light: Vector3 = world.light_at(global_position + Vector3.UP)
        paint.set_shader_parameter("shade", light)
        hemp.set_shader_parameter("shade", light)
    _hang(minf(delta, .034))

func _look() -> void:
    for i in 2:
        var can: bool = carry.seen[i] and carry.holds[i] == &"" and not doors.busy and not doors.riding and carry.at(i).distance_to(_loop()) < NEAR
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            held = i
            carry.holds[i] = &"rope"
            carry.buzz(i, .4, .04)
            combat.noise.play("grab", _loop(), .35, 1.2)
            return

func _comes_open() -> void:
    tied = false
    knot.visible = false
    carry.buzz(held, .7, .07)
    combat.noise.play("swish", knot.global_position, .35, .8)
    opened.emit()

# ------------------------------------------------------------------ how it hangs

## A row of points that fall, and are drawn together again until each is as far from the next as it was.
func _hang(delta: float) -> void:
    var a := _at_her()
    var b := knot.global_transform * LEAVES
    var free := not tied and held < 0
    if not tied and held >= 0:
        b = carry.at(held)
    if now.is_empty():
        for k in PARTS + 1:
            now.append(a.lerp(b, k / float(PARTS)))
        was = now.duplicate()
    var step := LONG / PARTS
    var low := PackedFloat32Array()
    for k in PARTS + 1:
        var p := now[k]
        var y: float = world.height_at(p.x, p.z)
        low.append((y if not is_nan(y) else -1e6) + THICK)
        var go := (p - was[k]) * .97
        was[k] = p
        now[k] = p + go + Vector3.DOWN * 9.8 * delta * delta
    for n in 10:
        now[0] = a
        if not free:
            now[PARTS] = b
        for k in PARTS:
            var d := now[k + 1] - now[k]
            var off := d * (1. - step / maxf(d.length(), 1e-4)) * .5
            now[k] += off
            now[k + 1] -= off
        for k in PARTS + 1:
            if now[k].y < low[k]:
                now[k].y = low[k]
                was[k] = was[k].lerp(now[k], .5) # it does not slide far
    now[0] = a
    if not free:
        now[PARTS] = b
    var many := pieces.multimesh
    var box := AABB(now[0], Vector3.ZERO)
    for k in PARTS:
        box = box.expand(now[k + 1])
        many.set_instance_transform(k, _piece(now[k], now[k + 1]))
    # And what has been drawn out of the knot.
    var loose := tied and held >= 0
    many.set_instance_transform(PARTS, _piece(_loop(), carry.at(held)) if loose else _piece(now[0], now[1]))
    pieces.custom_aabb = box.grow(.3)
    Growth.both(many)

static func _piece(a: Vector3, b: Vector3) -> Transform3D:
    var y := b - a
    if y.length() < 1e-4:
        y = Vector3.UP * 1e-4
    var x := y.cross(Vector3(.31, .17, .94)).normalized()
    # A little longer, so that they meet where it bends.
    return Transform3D(Basis(x, y * (1. + .006 / y.length()), x.cross(y).normalized()), (a + b) / 2.)
