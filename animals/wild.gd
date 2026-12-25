extends Node3D
## The deer of the valley, in small parties. Knows where they can go, and passes on a fright.

const Stag := preload("stag.gd")
const roam := 24. # how far from its middle a party spreads out

@export var world: Node3D
@export var head: Node3D
@export var day: Node3D
@export var combat: Node3D

var all: Array[Node3D] = []
var map: PackedByteArray # one for every two metres of land: can a deer stand there
var wide := 0
var corner := Vector2.ZERO
var step := 2.
var rush := 0. # how fast the player goes: 0 creeping or still, 1 running
var last := Vector3.INF
var blood := preload("blood.gd").new()
var noise: Node3D:
    get: return combat.noise

func _ready() -> void:
    add_to_group(&"wild")
    if not world.is_node_ready():
        await world.ready
    var info: Dictionary = world.far.get_meta("deer", {})
    if info.is_empty():
        return
    blood.world = world
    blood.top_level = true
    add_child(blood)
    map = info.map
    wide = info.wide
    corner = info.corner
    step = info.step
    for party: Vector3 in info.parties: # where, and how many
        for i in int(party.z):
            var s := Stag.new()
            s.herd = self
            s.world = world
            s.player = head
            s.home = Vector2(party.x, party.y)
            s.size = [1., .93, .87][i % 3] * randf_range(.98, 1.02)
            add_child(s)
            s.add_to_group(&"beast")
            var p := s.home
            for n in 30:
                var q := s.home + Vector2(randf_range(-9., 9.), randf_range(-9., 9.))
                if open_at(q) and all.all(func(o: Node3D): return Vector2(o.position.x, o.position.z).distance_to(q) > 2.5):
                    p = q
                    break
            s.position = Vector3(p.x, 0, p.y)
            s.rotation.y = randf() * TAU
            var t := randf_range(.86, 1.06)
            s.setup(Vector3(t, t * randf_range(.95, 1.), t * randf_range(.90, 1.)))
            all.append(s)

func _process(delta: float) -> void:
    var now := head.global_position
    if last != Vector3.INF:
        var fast := Vector2(now.x - last.x, now.z - last.z).length() / maxf(delta, .001)
        if fast < 20.:
            rush = lerpf(rush, clampf((fast - .7) / 4.4, 0., 1.), 1. - exp(-delta * 2.5))
    last = now

func open_at(p: Vector2) -> bool:
    var i := int((p.x - corner.x) / step)
    var j := int((p.y - corner.y) / step)
    return i >= 0 and i < wide and j >= 0 and j * wide + i < map.size() and map[j * wide + i] > 0

## Which way to lean so as not to walk into another.
func crowd(me: Node3D) -> Vector2:
    var push := Vector2.ZERO
    for o in all:
        var d := Vector2(me.global_position.x - o.global_position.x, me.global_position.z - o.global_position.z)
        if o != me and d.length_squared() < 5. and d.length_squared() > .001:
            push += d.normalized()
    return push

## One runs, and the rest run too.
func alarm(who: Node3D) -> void:
    for o in all:
        if o != who and o.global_position.distance_to(who.global_position) < 26.:
            o.startle(randf_range(.1, .7))

## Something came down here with a noise.
func startle(where: Vector3, reach: float) -> void:
    for o in all:
        var d: float = o.global_position.distance_to(where)
        if d < reach:
            o.startle(randf_range(.0, .15) + d * .02)
            alarm(o)
