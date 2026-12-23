extends Node3D
## Who lives in the town, and what they do with their day.

const Person := preload("person.gd")

@export var world: Node3D
@export var head: Node3D

func _ready() -> void:
    var who: Dictionary = world.far.get_meta("people")
    for kind: String in who:
        if not ResourceLoader.exists("res://people/%s.glb" % kind):
            continue
        var script: Script = {"smith": Smith, "swordmaster": Swordmaster, "maid": Maid}.get(kind, Person)
        var p: Node3D = script.new()
        add_child(p)
        var at: Array = who[kind]
        p.position = at[0]
        p.rotation.y = at[1]
        p.set_meta("floor", at[2])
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

## Drills on his own. When somebody comes up to him he lowers the sword and turns to them.
class Swordmaster extends "res://people/person.gd":
    var wait := 3.
    var facing := NAN

    func act(delta: float) -> void:
        if is_nan(facing):
            facing = rotation.y
        var to := player.global_position - global_position
        var close := away < 4.5
        var want := atan2(to.x, to.z) if close else facing
        rotation.y = lerp_angle(rotation.y, want, 1. - exp(-delta * 2.4))
        if close:
            play("idle")
            wait = 2.5
            return
        wait -= delta
        if wait > 0.:
            return
        var cuts := ["cut_high", "cut_side", "block"].filter(func(c: String): return clips.has_animation(c))
        if clips.current_animation == "guard" and cuts:
            var cut: String = cuts.pick_random()
            play(cut)
            clips.queue("guard")
            wait = clips.get_animation(cut).length + randf_range(1.2, 3.)
        else:
            play("guard" if clips.current_animation == "idle" or not cuts else "idle")
            wait = randf_range(2., 5.)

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
