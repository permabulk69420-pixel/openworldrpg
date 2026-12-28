extends Node3D
## The player's footsteps, one for so much ground covered, whether by the stick or on foot. What they sound like goes by
## what is underfoot: tools/steps.py has a map of that.

const KINDS := ["grass", "leaves", "earth", "gravel", "mud", "stone", "wood"]
const MANY := 6 # recordings of each
const STONE := 5
const WOOD := 6
const WALK := .80 # metres to a step
const RUN := 1.65
const LOUD := -13. # decibels

@export var world: Node3D
@export var doors: Node3D
@export var player: CharacterBody3D

var sounds := {}
var ground: PackedByteArray
var wide: int
var corner: Vector2i
var feet: Array[AudioStreamPlayer3D] = []
var foot := 0
var was := Vector3.INF
var gone := WALK * .5 # since the last step
var speed := Vector3.ZERO # smoothed, so that jostling against a wall takes one nowhere
var fast := 0.
var last := {}

func _ready() -> void:
    for kind: String in KINDS:
        sounds[kind] = range(MANY).map(func(i: int): return load("res://player/steps/%s_%d.wav" % [kind, i]))
    var map := load("res://player/steps/ground.res")
    ground = map.get_meta("kinds")
    wide = map.get_meta("wide")
    corner = map.get_meta("corner")
    for i in 2:
        var p := AudioStreamPlayer3D.new()
        p.unit_size = 2.5
        p.max_distance = 20.
        p.max_polyphony = 2
        add_child(p)
        feet.append(p)
    # Off the ground with one foot and back on it with both.
    player.leapt.connect(func() -> void: _step(player.global_position, Vector3.FORWARD))
    player.landed.connect(func() -> void:
        for i in 2:
            _step(player.global_position, Vector3.FORWARD)
            feet[1 - foot].volume_db += 5.
            feet[1 - foot].pitch_scale *= .88)

func _physics_process(delta: float) -> void:
    var at := player.global_position
    var way := at - was
    way.y = 0.
    was = at
    # A door or a night's sleep is no step.
    if not way.is_finite() or way.length() > .6 or not player.is_on_floor() or not player.is_physics_processing():
        return
    speed = speed.lerp(way / delta, 1. - exp(-delta * 12.))
    fast = speed.length()
    if fast < .30:
        gone = WALK * .5
        return
    gone += fast * delta
    var step := lerpf(WALK, RUN, smoothstep(2.2, 5.6, fast))
    if gone >= step:
        gone = fmod(gone, step)
        _step(at, speed / fast)

func _step(at: Vector3, way: Vector3) -> void:
    var kind := under(at)
    var i := randi() % MANY
    if i == last.get(kind, -1):
        i = (i + 1) % MANY
    last[kind] = i
    var p := feet[foot]
    foot = 1 - foot
    p.global_position = at + way.cross(Vector3.UP) * (.12 if foot else -.12)
    p.stream = sounds[KINDS[kind]][i]
    p.volume_db = LOUD + lerpf(-5., 3., smoothstep(.4, 5., fast)) + randf_range(-1.5, 1.)
    p.pitch_scale = randf_range(.94, 1.06) * lerpf(.97, 1.05, smoothstep(2., 5.6, fast))
    p.play()

## Which of KINDS the player stands on.
func under(at: Vector3) -> int:
    if doors.room:
        # Flagstones in the round room of the herb shop, in the taproom of the rough tavern and in its cellar, and boards
        # everywhere else.
        if doors.room.places.has("pit") or doors.room.places.get("doors") and doors.room.to_local(at).z > -.4:
            return STONE
        return STONE if doors.room.places.get("brew") and doors.room.to_local(at).x < .4 else WOOD
    var x := floori(at.x) - corner.x
    var z := floori(at.z) - corner.y
    if x < 0 or z < 0 or x >= wide or z >= ground.size() / wide:
        return 0
    var kind: int = ground[z * wide + x]
    var land: float = world.height_at(at.x, at.z)
    if is_finite(land) and at.y > land + .07:
        return _built(at)
    return STONE if player.get_floor_normal().y < .72 else kind

# On something that stands on the land: the bridge and doorsteps are stone, and what else can be stood on is mostly wood.
func _built(at: Vector3) -> int:
    return STONE if Vector2(at.x - 30.6, at.z - 409.).length() < 12. or doors.outside.any(func(d: Object) -> bool: return d.ring.distance_to(at) < 2.5) else WOOD
