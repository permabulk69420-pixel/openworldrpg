extends Node3D
## The butcher's hens, and what comes for them at night. By day there are feathers, blood and tracks. After dark, when somebody
## waits near the house without a light, the wolf comes up between the fences from the wood by the lake. The hens hear him
## first. Whoever is found out either has him at his throat or sees him go, and the next night he is back.

const Growth := preload("res://world/growth.gd")
const CLUCKS := [preload("res://world/sound/hen_1.wav"), preload("res://world/sound/hen_3.wav"), preload("res://world/sound/hen_4.wav"), preload("res://world/sound/hen_0.wav")]
const HOUSE := Vector2(-104, 431)
const DOOR := Vector2(-102.6, 431.2)
# From behind the shed, between the paddock and the gardens, to the side of the house that lies open.
const WAY := [Vector2(-104, 473), Vector2(-107.6, 470.5), Vector2(-107.2, 461), Vector2(-106.4, 455), Vector2(-105.9, 444.5), Vector2(-106.1, 437.6), Vector2(-106.2, 431.6)]
const SEAT := [Vector2(-104.4, 423.4), .10] # the bench by the birch, and how it is turned
const FROM := 21.7 # the hours when he dares
const TILL := 4.4
const NEAR := 36. # how near one has to be waiting

@export var world: Node3D
@export var head: Node3D
@export var day: Node3D
@export var things: Node3D
@export var doors: Node3D
@export var life: Node3D
@export var talk: Node3D
@export var book: Node3D
@export var wild: Node3D
@export var rest: Node3D

var wolf: Node3D
var on := false # he is on his way, or there
var patience := 0.
var done := -9 # the last night that is over
var tries := 0
var looked := false # you have seen what lies about there
var waited := false # and have been there when he came
var slain := false
var next := 0.
var next_light := 0.
var marks := MultiMeshInstance3D.new()
var bench: MeshInstance3D
var wood := ShaderMaterial.new()
var voice := AudioStreamPlayer3D.new()
var dog := AudioStreamPlayer3D.new()

func _ready() -> void:
    add_child(marks)
    voice.unit_size = 4.
    voice.max_distance = 60.
    voice.max_polyphony = 4
    add_child(voice)
    dog.stream = preload("res://world/sound/dog_0.wav")
    dog.unit_size = 14.
    dog.max_distance = 200.
    add_child(dog)
    rest.seats.append([SEAT[0].x, SEAT[0].y, SEAT[1], .75, SEAT[1]])
    if not book.is_node_ready():
        await book.ready
    book.quests.add(_tell)

func _process(delta: float) -> void:
    var here := Vector2(head.global_position.x, head.global_position.z).distance_to(HOUSE)
    var stage: int = talk.stage("butcher")
    if not bench and here < 90. and not doors.room and not is_nan(world.height_at(HOUSE.x, HOUSE.y)):
        _lay()
    marks.visible = here < 60. and stage != talk.DONE
    if bench and here < 60.:
        next_light -= delta
        if next_light < 0.:
            next_light = 2. if day.pace < 2. else .25
            _shade()
    if not wolf:
        if not wild.wolves:
            return
        wolf = wild.wolves[0]
    # The clouds leave the moon when there is somebody there to see him by it.
    var watch: bool = stage == talk.ASKED and not doors.room and here < 90. and (day.hour > FROM - .4 or day.hour < TILL + .3)
    day.clear = move_toward(day.clear, 1. if watch else 0., delta / 7.)
    if stage != talk.ASKED or doors.room:
        return
    looked = looked or here < 5.5
    # It counts wherever he was killed. But if he was left to lie there is another one.
    if wolf.state == wolf.DOWN:
        slain = true
    elif not things.has(&"pelt"):
        slain = false
    if on:
        _goes(delta)
        return
    var tonight: int = day.days if day.hour > 12. else day.days - 1
    if tonight != done and tries > 1:
        done = tonight
    var dark: bool = day.hour > FROM or day.hour < TILL
    if not dark or tonight == done or here > NEAR or life.down or wolf.state == wolf.DOWN or things.has(&"pelt") or wolf.away < 44. or wolf.loss > 0.:
        patience = 0.
        if not dark:
            tries = 0
        return
    if wolf._burns():
        patience = 0. # not while there is a light
        return
    patience += delta * maxf(1., day.pace) * (1. if wild.rush < .3 else .4)
    if patience > 20. + tries * 25.:
        patience = 0.
        on = true
        waited = true
        next = 3.
        wolf.raid(PackedVector2Array(WAY))
        dog.global_position = Vector3(-87, head.global_position.y + 1., 456)
        dog.play()

func _goes(delta: float) -> void:
    if wolf.state == wolf.DOWN or not wolf.raids:
        on = false
        tries += 1
        if wolf.fed or wolf.state == wolf.DOWN or wolf.loss > 0. or wolf.life < .9:
            tries = 9
        return
    # The hens hear him long before you do.
    var close: float = wolf._at().distance_to(HOUSE)
    next -= delta
    if next < 0. and close < 34.:
        var wild_ := clampf(inverse_lerp(26., 4., close), 0., 1.)
        next = lerpf(2.4, .24, wild_) * randf_range(.6, 1.5)
        voice.global_position = Vector3(HOUSE.x, world.height_at(HOUSE.x, HOUSE.y) + .8, HOUSE.y)
        voice.stream = CLUCKS.pick_random()
        voice.volume_db = lerpf(-9., 1., wild_)
        voice.pitch_scale = randf_range(1.02, 1.16) + wild_ * .22
        voice.play()

# ------------------------------------------------------------------ what lies and stands there

func _ground(p: Vector2) -> Vector3:
    return Vector3(p.x, world.height_at(p.x, p.y), p.y)

func _lay() -> void:
    var luck := RandomNumberGenerator.new()
    luck.seed = 8
    var all: Array = [] # where, which picture, how big, how turned
    for i in 30:
        var r := 3.4 * pow(luck.randf(), .8) + .3
        all.append([DOOR + Vector2.from_angle(luck.randf_range(-1.7, 1.9)) * r, luck.randi() % 2, luck.randf_range(.10, .17), luck.randf() * TAU])
    var out := PackedVector2Array(WAY)
    out.reverse()
    var gone := 0.
    var foot := 0
    for i in out.size() - 1:
        var to := out[i + 1] - out[i]
        var along := to.normalized()
        while gone < to.length() and foot < 78:
            var p := out[i] + along * gone + along.orthogonal() * (.10 if foot % 2 else -.10) + Vector2(luck.randf_range(-.03, .03), luck.randf_range(-.03, .03))
            all.append([p, 3, luck.randf_range(.19, .215), atan2(-along.x, -along.y) + luck.randf_range(-.15, .15)])
            if foot % 5 == 0:
                all.append([p + Vector2(luck.randf_range(-.3, .3), luck.randf_range(-.3, .3)), 2, luck.randf_range(.55, .95) * (1. - foot / 130.), luck.randf() * TAU])
            if foot % 9 == 4 and foot < 50:
                all.append([p + Vector2(luck.randf_range(-.6, .6), luck.randf_range(-.6, .6)), luck.randi() % 2, .13, luck.randf() * TAU])
            foot += 1
            gone += .56
        gone -= to.length()
    for i in 4:
        all.append([DOOR + Vector2(luck.randf_range(0., .9), luck.randf_range(-.5, .7)), 2, luck.randf_range(.8, 1.2), luck.randf() * TAU])
    all = all.filter(func(m: Array) -> bool: return not is_nan(world.height_at(m[0].x, m[0].y)))
    var quad := PlaneMesh.new()
    quad.size = Vector2.ONE
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_colors = true
    many.use_custom_data = true
    many.mesh = quad
    many.instance_count = all.size()
    for i in all.size():
        var m: Array = all[i]
        var at := _ground(m[0])
        var x := (_ground(m[0] + Vector2(.2, 0)) - at).normalized()
        var z := (_ground(m[0] + Vector2(0, .2)) - at).normalized()
        var up := z.cross(x).normalized()
        var b := Basis(x, up, x.cross(up)) * Basis(Vector3.UP, m[3])
        if m[1] < 2:
            b = b * Basis(Vector3(luck.randf_range(-1., 1.), 0, luck.randf_range(-1., 1.)).normalized(), luck.randf_range(.05, .5))
        many.set_instance_transform(i, Transform3D(b.scaled_local(Vector3.ONE * m[2]), at + up * (.040 if m[1] > 1 else luck.randf_range(.045, .085))))
        many.set_instance_custom_data(i, Color((m[1] + .5) / 4., 0, 0, 0))
    marks.multimesh = many
    var paint := ShaderMaterial.new()
    paint.shader = preload("signs.gdshader")
    paint.set_shader_parameter("shapes", preload("signs.png"))
    marks.material_override = paint
    marks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    marks.custom_aabb = AABB(Vector3(-125, -60, 415), Vector3(40, 90, 90))
    bench = MeshInstance3D.new()
    var model: Node3D = load("res://animals/seat.glb").instantiate()
    bench.mesh = (model.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D).mesh
    model.free()
    wood.shader = preload("res://things/thing.gdshader")
    wood.set_shader_parameter("albedo", preload("seat_albedo.jpg"))
    wood.set_shader_parameter("shine", .05)
    bench.material_override = wood
    bench.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    bench.visibility_range_end = 80.
    add_child(bench)
    var long := Vector2(cos(SEAT[1]), -sin(SEAT[1])) * .5
    var a := _ground(SEAT[0] - long)
    var b := _ground(SEAT[0] + long)
    var x := (b - a).normalized()
    var up := Basis(Vector3.UP, SEAT[1]).z.cross(x).normalized()
    bench.global_transform = Transform3D(Basis(x, up, x.cross(up)), (a + b) / 2.)
    var solid := StaticBody3D.new()
    var shape := CollisionShape3D.new()
    var box := BoxShape3D.new()
    box.size = Vector3(1.5, .46, .30)
    shape.shape = box
    shape.position.y = .23
    solid.add_child(shape)
    bench.add_child(solid)
    _shade()

func _shade() -> void:
    var light: Vector3 = world.light_at(bench.global_position + Vector3.UP * .4)
    wood.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))
    if marks.visible:
        var many := marks.multimesh
        for i in many.instance_count:
            var l: Vector3 = world.light_at(many.get_instance_transform(i).origin)
            many.set_instance_color(i, Color(l.x, l.y, l.z))
        Growth.both(many)

# ------------------------------------------------------------------ for the book

func _tell() -> Dictionary:
    var stage: int = talk.stage("butcher")
    if stage < talk.ASKED:
        return {}
    var over: bool = stage == talk.DONE
    var pelt: bool = over or things.has(&"pelt") > 0
    var dead: bool = pelt or slain
    var steps := []
    if looked or not dead:
        steps.append(["Look round the hen house", looked])
    if waited or not dead:
        steps.append(["Wait near it after dark, with no torch", waited])
    steps.append(["Kill the wolf", dead])
    if dead:
        steps.append(["Skin it with the knife", pelt])
    if pelt:
        steps.append(["Bring Tomas the pelt", over])
    return {"name": "The hen house", "who": "Tomas, at the butcher's stall", "done": over, "steps": steps,
        "about": "A wolf takes Tomas's hens at night. The hen house is across the road from his stall, by the birch. " +
            ("There are feathers and blood, and tracks that go south, to the wood by the lake." if looked else "There's a bench there. Sitting down makes the time go by.")}
