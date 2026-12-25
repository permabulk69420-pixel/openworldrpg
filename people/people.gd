extends Node3D
## Who lives in the town, and what they do with their day.

const Person := preload("person.gd")

const HOURS := {"guard_a": Vector2(-1., 25.), "guard_b": Vector2(-1., 25.), "smith": Vector2(6.7, 20.2), "farmer": Vector2(5.9, 20.4), "butcher": Vector2(6.8, 19.6), "maid": Vector2(6.2, 20.8), "swordmaster": Vector2(7., 21.)}

@export var world: Node3D
@export var head: Node3D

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

## Hammers at the anvil, and the anvil rings when the hammer lands.
class Smith extends "res://people/person.gd":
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
    const SPEED := 1.2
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
        global_position += Vector3(sin(rotation.y), 0, cos(rotation.y)) * SPEED * delta
        settle()
        if to.length() < .5:
            if next == 0 or next == way.size() - 1:
                step = 1 if next == 0 else -1
                rest = randf_range(6., 14.)
            next += step
