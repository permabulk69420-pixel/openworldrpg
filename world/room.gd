extends Node3D
## The inside of a house. While the player is in it, it stands in for the world: it says how light it is and how high the
## floor lies, and lights hands, weapons and people by its hearth.

const Fire := preload("fire.gd")
const Person := preload("res://people/person.gd")
const Folk := preload("res://talk/folk.gd")

var sun_way := Vector3(.01, 1., 0.) # the fire takes the sun's place
var night := 0. # how far the day has gone from the windows
var far: Node3D = self
var places: Dictionary
var air: PackedFloat32Array
var air_night: PackedFloat32Array
var seats: Array[Node3D] = []
var lit := -1. # what `night` was when the guests were last lit
var size: Vector3i
var corner: Vector2
var step: float
var heights: PackedFloat32Array
var fire: Vector3
var fires := PackedVector3Array() # where there are several: the torches of the cellar
var player: Node3D
var chat: Array = [] # what the guests say to each other, from folk.gd
var next := 0 # which line is next
var quiet := 5. # and in how long
var mouth := AudioStreamPlayer3D.new()

func _ready() -> void:
    mouth.unit_size = 1.6
    mouth.max_distance = 14.
    mouth.volume_db = -3.
    add_child(mouth)
    # See `_wake` in world.gd.
    var flames: MultiMesh = $Flames.multimesh
    flames.set_instance_custom_data(0, Color.WHITE)
    places = get_meta("places")
    air = get_meta("air")
    air_night = get_meta("air_night")
    size = get_meta("air_size")
    corner = get_meta("air_at")
    step = get_meta("air_step")
    heights = get_meta("air_heights")
    fire = to_global(spot(places.fire) + Vector3.UP * .2)
    if places.has("fires"):
        _torches()
        return
    var hearth := Fire.new()
    hearth.wide = Vector2(.30, .16)
    hearth.tall = .46
    hearth.tongues = 13
    hearth.sparks = 10
    hearth.position = spot(places.fire)
    if places.has("fire_turn"):
        hearth.rotation.y = places.fire_turn
    add_child(hearth)

func _torches() -> void:
    for f: Array in places.fires:
        fires.append(to_global(spot(f)))
        var torch := Fire.new()
        torch.wide = Vector2(.042, .042)
        torch.tall = .23
        torch.tongues = 6
        torch.sparks = 0
        torch.bed = false
        torch.leads = fires.size() == 1
        torch.speaks = fires.size() in [1, 3]
        torch.loud = -6.
        torch.position = spot(f)
        add_child(torch)

## The fire that somebody at `p` is lit by.
func _by(p: Vector3) -> Vector3:
    var best := fire
    for f in fires:
        if f.distance_squared_to(p) < best.distance_squared_to(p):
            best = f
    return best

static func spot(p: Array) -> Vector3:
    return Vector3(p[0], p[1], p[2])

## Somebody new in the room. `clip` is what they do.
func seat(kind: String, where: Vector3, facing: float, clip: String, head: Node3D) -> Node3D:
    if not ResourceLoader.exists("res://people/%s.glb" % kind):
        return null
    var p: Node3D = preload("guest.gd").new()
    p.habit = clip
    add_child(p)
    p.position = where
    p.rotation.y = facing
    p.setup(kind, self, head)
    seats.append(p)
    _light(p)
    return p

func _light(p: Node3D) -> void:
    var at := p.global_position + Vector3.UP * 1.1
    var warm := _air(at)
    var to := (_by(at) - at).normalized() * minf(warm.w * 1.7, 1.6)
    # A candle on the table lights a face more than a fire across the room.
    for f: Array in places.flames:
        var way := to_global(spot(f)) - at
        to += way.normalized() * .42 / (way.length_squared() + .35) * smoothstep(2.2, 1.4, way.length())
    for m in p.paints:
        m.set_shader_parameter("fire", to)
        m.set_shader_parameter("shade", Vector3(0., clampf(_grey(warm) * 2.1, .14, 1.4), 0.))

static func _grey(c: Vector4) -> float:
    return c.x * .3 + c.y * .55 + c.z * .15

## The light in the air at a place: three colours of steady light, and the fire's.
func _air(p: Vector3) -> Vector4:
    p = to_local(p)
    var best := 0
    for i in heights.size():
        if absf(heights[i] - p.y) < absf(heights[best] - p.y):
            best = i
    var u := clampf((p.x - corner.x) / step, 0., size.x - 1.001)
    var v := clampf((p.z - corner.y) / step, 0., size.z - 1.001)
    var i := int(u)
    var j := int(v)
    var get_ := func(a: int, b: int) -> Vector4:
        var k := ((best * size.z + b) * size.x + a) * 4
        return Vector4(air[k], air[k + 1], air[k + 2], air[k + 3]).lerp(Vector4(air_night[k], air_night[k + 1], air_night[k + 2], air_night[k + 3]), night)
    var a: Vector4 = get_.call(i, j)
    var b: Vector4 = get_.call(i + 1, j)
    var c: Vector4 = get_.call(i, j + 1)
    var d: Vector4 = get_.call(i + 1, j + 1)
    return a.lerp(b, u - i).lerp(c.lerp(d, u - i), v - j)

func light_at(p: Vector3, _otherwise := Vector3.ZERO) -> Vector3:
    var l := _air(p)
    return Vector3(clampf(l.w * .8, 0., 1.6), clampf(_grey(l) * 1.3, .04, 1.4), 0.)

## What tools/around.gd saw of it, for what shines: one of the names in shaders/around.gdshaderinc.
func about(what: String) -> Variant:
    for m: MeshInstance3D in find_children("*_fine", "MeshInstance3D", false):
        return (m.mesh.surface_get_material(0) as ShaderMaterial).get_shader_parameter(what)
    return null

func floor_at(x: float, z: float) -> float:
    return height_at(x, z)

func height_at(_x: float, _z: float) -> float:
    return global_position.y + places.get("floor", 0.)

## Set the lights of the whole game to this room's. Once the player has left, day.gd sets them again.
func enter(head: Node3D) -> void:
    player = head
    RenderingServer.global_shader_parameter_set(&"sky_light", Vector3(1.05, .92, .80))
    RenderingServer.global_shader_parameter_set(&"side_light", Vector3(1.0, .82, .62))
    RenderingServer.global_shader_parameter_set(&"ground_light", Vector3(.50, .36, .22))
    RenderingServer.global_shader_parameter_set(&"haze", Vector4(0, 0, 0, 0))
    _warm()

func leave() -> void:
    player = null

func _process(delta: float) -> void:
    if player:
        _warm()
        if chat:
            _chatter(delta)
    if absf(night - lit) > .03:
        lit = night
        for p in seats:
            _light(p)

## The next line, by whoever's turn it is, as long as there is somebody near enough to hear it.
func _chatter(delta: float) -> void:
    quiet -= delta
    if quiet > 0.:
        return
    var line: Array = chat[next]
    var who: Array = seats.filter(func(p: Node3D) -> bool: return p.kind == line[0])
    var spoken := Folk.voice(line[0], line[1])
    if not who or not ResourceLoader.exists(spoken) or who[0].global_position.distance_to(player.global_position) > 12.:
        quiet = 2.
        return
    next = (next + 1) % chat.size()
    mouth.stream = load(spoken)
    mouth.global_position = who[0].global_position + Vector3.UP * 1.1
    mouth.play()
    who[0].minding = "talk"
    var long := mouth.stream.get_length()
    get_tree().create_timer(long + .2, false).timeout.connect(func() -> void:
        if is_instance_valid(who[0]):
            who[0].minding = "")
    # A breath before the answer, and a while between one matter and the next.
    quiet = long + (randf_range(.6, 1.6) if next % 2 else randf_range(9., 22.))
    if next == 0:
        quiet += 90.

func _warm() -> void:
    var at := player.global_position + Vector3.DOWN * .35 - player.global_basis.z * .3
    RenderingServer.global_shader_parameter_set(&"sun_way", (_by(at) - at).normalized())
    RenderingServer.global_shader_parameter_set(&"sun_light", Vector3(3.4, 1.35, .40) * Fire.now)
    RenderingServer.global_shader_parameter_set(&"shade_here", light_at(at) * (Vector3(.8, .36, 1.) if fires else Vector3.ONE))
