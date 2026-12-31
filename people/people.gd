extends Node3D
## Who lives in the town, and what they do with their day.

const Person := preload("person.gd")

const HOURS := {"guard_a": Vector2(-1., 25.), "guard_b": Vector2(-1., 25.), "smith": Vector2(6.7, 20.2), "farmer": Vector2(5.9, 20.4), "butcher": Vector2(6.8, 19.6), "maid": Vector2(6.2, 20.8), "swordmaster": Vector2(7., 21.)}

# Of the walled town, those who keep other hours than the rest. The watch is always out.
const HILL_HOURS := {"breadwife": Vector2(6.4, 19.4), "clothier": Vector2(7.2, 19.), "grower": Vector2(6.6, 18.8), "loader": Vector2(6.8, 19.2), "matron": Vector2(8.2, 19.6), "elder": Vector2(8., 19.)}
const PACE := {"maid": 1., "goodwife": 1., "matron": .9, "tenant": 1.15, "loader": 1.15, "elder": .62} # what their clips walk at
const COMES := 300. # metres from the middle of the walled town where its people are fetched
const LEAVES := 380.

@export var world: Node3D
@export var head: Node3D

var hill: Dictionary = (load("res://people/hill.json") as JSON).data
var hill_middle := Vector2(hill.middle[0], hill.middle[1])
var waited: Array[String] = [] # files still on their way
var kept: Array[Resource] = [] # and those that are here
var due: Array = [] # who is still to be put in his place
var there := false

func _ready() -> void:
    var who: Dictionary = world.far.get_meta("people")
    for kind: String in who:
        if not ResourceLoader.exists("res://people/%s.glb" % kind):
            continue
        var script: Script = {"smith": Smith, "butcher": Butcher, "swordmaster": preload("swordmaster.gd"), "maid": Maid, "guard_a": preload("guard.gd"), "guard_b": preload("guard.gd")}.get(kind, Person)
        var p: Node3D = script.new()
        add_child(p)
        var at: Array = who[kind]
        p.position = at[0]
        p.rotation.y = at[1]
        p.set_meta("floor", at[2])
        p.hours = HOURS.get(kind, p.hours)
        if at.size() > 3:
            p.set_meta("way", at[3])
        p.setup(kind, world, head)

## The people of the walled town are only there while the player is somewhere near it: read in the background, and then
## put down one at a time, all of it long before anybody can be seen.
func _process(_delta: float) -> void:
    var far := Vector2(head.global_position.x, head.global_position.z).distance_to(hill_middle)
    if not there:
        if far < COMES:
            there = true
            due = hill.who.keys()
            for kind: String in due:
                for part: String in [".glb", "_albedo.jpg", "_normal.jpg", "_hair.png"]:
                    var file := "res://people/" + kind + part
                    if ResourceLoader.exists(file):
                        ResourceLoader.load_threaded_request(file)
                        waited.append(file)
    elif waited:
        while waited and ResourceLoader.load_threaded_get_status(waited[-1]) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
            kept.append(ResourceLoader.load_threaded_get(waited.pop_back()))
    elif due:
        if Engine.get_process_frames() % 12 == 0:
            _put(due.pop_back())
        if not due:
            kept.clear()
    elif far > LEAVES:
        there = false
        for kind: String in hill.who:
            get_node(kind).free()

func _put(kind: String) -> void:
    var guards := kind.begins_with("watch_")
    var has: Dictionary = hill.who[kind]
    var p: Node3D = (preload("guard.gd") if guards else (Maid if has.has("way") else Person)).new()
    add_child(p)
    p.position = Vector3(has.at[0], 0, has.at[1])
    p.rotation.y = has.at[2]
    p.hours = Vector2(-1., 25.) if guards else HILL_HOURS.get(kind, p.hours)
    if has.has("way"):
        var way := PackedVector3Array()
        for q: Array in has.way:
            way.append(Vector3(q[0], q[2], q[1]) if guards else Vector3(q[0], 0, q[1]))
        p.set_meta("way", way)
    p.setup(kind, world, head)

## Hammers at the anvil, and the anvil rings when the hammer lands. He stops for whoever comes up to him, and goes on when
## that one has been gone for a moment.
class Smith extends "res://people/person.gd":
    const STOPS := 3.4 # metres
    const GOES_ON := 4.6
    const BREATH := 1.6 # seconds
    var stopped := 0. # until he goes on
    var hand := -1
    var last := Vector2.ZERO # where the hammer hand was, and how fast it moved
    var ring: AudioStreamPlayer3D
    var hits := range(3).map(func(i: int): return load("res://world/sound/anvil_%d.wav" % i))

    func act(delta: float) -> void:
        if not ring:
            sharp = true
            ring = AudioStreamPlayer3D.new()
            ring.unit_size = 7.
            ring.max_distance = 130.
            ring.volume_db = -5.
            ring.max_polyphony = 3
            add_child(ring)
            ring.position = Vector3(0, .85, .55)
            hand = skeleton.find_bone("hand_r")
            for m in paints:
                m.set_shader_parameter("fire", to_global(Vector3(-1.9, 1., -1.2)).direction_to(to_global(Vector3.ZERO)) * -.2)
        if away < (GOES_ON if stopped > 0. else STOPS):
            stopped = BREATH
        stopped -= delta
        if stopped > 0.:
            play("idle")
            last = Vector2.ZERO
            return
        play("work")
        var y := skeleton.get_bone_global_pose(hand).origin.y
        var speed := (y - last.x) / maxf(delta, .001)
        # It was coming down fast and has stopped.
        if last.y < -1.2 and speed > -.5:
            ring.stream = hits[0 if randf() < .7 else randi_range(1, 2)]
            ring.pitch_scale = randf_range(.96, 1.05)
            ring.play()
            last = Vector2(y, 0.)
            return
        last = Vector2(y, minf(speed, lerpf(last.y, 0., .2)))

## Chops at his block, and the block sounds when the cleaver comes down.
class Butcher extends "res://people/person.gd":
    const CUTS := [.9, 2.75, 3.75, 10.6, 11.6] # when it does, in his clip
    var last := 0.
    var knock: AudioStreamPlayer3D
    var hits := range(3).map(func(i: int): return load("res://combat/sound/chop_%d.wav" % i))

    func act(_delta: float) -> void:
        if not knock:
            knock = AudioStreamPlayer3D.new()
            knock.unit_size = 3.5
            knock.max_distance = 60.
            knock.volume_db = -4.
            add_child(knock)
            knock.position = Vector3(-.07, 1., .57)
        play("work")
        var now := clips.current_animation_position
        for at: float in CUTS:
            if last < at and now >= at and now - last < .3:
                knock.stream = hits[randi() % 3]
                knock.pitch_scale = randf_range(.94, 1.06)
                knock.play()
        last = now

## Walks between the well and wherever else she has something to do, and stops for whoever is in the way.
class Maid extends "res://people/person.gd":
    var next := 1
    var step := 1
    var rest := 4.

    func act(delta: float) -> void:
        var way: PackedVector3Array = get_meta("way", PackedVector3Array())
        rest -= delta
        if way.size() < 2 or not clips.has_animation("walk") or rest > 0. or away < 1.6:
            play("idle")
            return
        play("walk")
        var to := way[next] - global_position
        to.y = 0.
        rotation.y = lerp_angle(rotation.y, atan2(to.x, to.z), 1. - exp(-delta * 4.))
        global_position += Vector3(sin(rotation.y), 0, cos(rotation.y)) * PACE[kind] * delta
        settle()
        if to.length() < .5:
            if next == 0 or next == way.size() - 1:
                step = 1 if next == 0 else -1
                rest = randf_range(6., 14.)
            next += step
