extends RefCounted
## Somebody who has been hit. He reels and cries out, runs for a guard and waits until it is settled, then walks back to where
## he was and goes on with his day. Too much of it and he goes down, but nobody dies: after a while he gets up again. Whoever
## is hit in a house stays where he is, and only shouts.

enum {REELS, RUNS, WAITS, BACK, DOWN, RISES}
const RUN := 3. # metres a second,
const MADE := 3.2 # and what the clip was made for
const WALK := 1.1
const FINDS := 3.4 # so near to a guard he has found him
const LIES := 24. # seconds on the ground

var p: Node3D
var law: Node3D
var state := REELS
var since := 0.
var harm := 0. # 1 and he goes down
var home: Vector3
var home_way := 0.
var fell_way := -1.
var thumped := false
var fast := 0.
var cried := false

func _init(who: Node3D, law_: Node3D) -> void:
    p = who
    law = law_
    home = who.global_position
    home_way = who.rotation.y
    who.minding = ""
    if not law.doors.room:
        who.learn()

func up() -> bool:
    return state != DOWN and state != RISES

func _go(to: int) -> void:
    state = to
    since = 0.

## Another one.
func hit(way: Vector3, much: float) -> void:
    harm += much
    if harm >= 1. and not law.doors.room and p.clips.has_animation("fall_back"):
        fell_way = 1. if Vector3(way.x, 0, way.z).dot(p.global_basis.z) > 0. else -1.
        thumped = false
        fast = 0.
        p.travel = Vector3.ZERO
        p.solid.get_child(0).set_deferred("disabled", true)
        p.clips.speed_scale = 1.
        p.clips.play("fall_back" if fell_way < 0. else "fall_front", .12)
        _go(DOWN)
    elif state in [REELS, WAITS, BACK]:
        _go(REELS)
        since = .25

func act(delta: float) -> void:
    since += delta
    match state:
        REELS:
            p.play("idle")
            if since > .55 and not cried:
                cried = true
                law.cry(p)
            if since > 1.15:
                if law.doors.room:
                    over()
                else:
                    _go(RUNS)
        RUNS:
            var guard: Node3D = law.nearest_guard(p.global_position)
            if law.settled():
                _go(BACK)
            elif guard == null:
                # Nobody to run to: away from you, then.
                var off: Vector3 = p.global_position - p.player.global_position
                off.y = 0.
                if off.length() > 26.:
                    _go(WAITS)
                else:
                    _runs(p.global_position + off.normalized() * 8., delta)
            else:
                _runs(guard.global_position, delta)
                if p.global_position.distance_to(guard.global_position) < FINDS:
                    law.told(guard)
                    _go(WAITS)
        WAITS:
            p.play("idle")
            fast = 0.
            var to: Vector3 = p.player.global_position - p.global_position
            p.rotation.y = lerp_angle(p.rotation.y, atan2(to.x, to.z), 1. - exp(-delta * 4.))
            if law.settled():
                _go(BACK)
            elif not law.known and since > 6.:
                _go(RUNS)
        BACK:
            var to := home - p.global_position
            to.y = 0.
            if to.length() < .35:
                p.play("idle")
                p.global_position = Vector3(home.x, p.global_position.y, home.z)
                p.rotation.y = lerp_angle(p.rotation.y, home_way, 1. - exp(-delta * 4.))
                if absf(angle_difference(p.rotation.y, home_way)) < .06:
                    over()
            else:
                p.play("walk" if p.clips.has_animation("walk") else "idle")
                p.clips.speed_scale = 1.
                _moves(home, WALK, delta)
        DOWN:
            if since > .95 and not thumped:
                thumped = true
                law.noise.play("thump", p.global_position + Vector3.UP * .2, 1., .75)
            p.lie(fell_way, delta)
            if since > LIES and p.away > 3.:
                p.clips.play("fall_back" if fell_way < 0. else "fall_front", .1, -.75, true)
                _go(RISES)
        RISES:
            p.unlie(delta)
            if since > p.clips.get_animation("fall_back" if fell_way < 0. else "fall_front").length / .75:
                harm = .35
                cried = false
                p.solid.get_child(0).set_deferred("disabled", false)
                p.clips.speed_scale = 1.
                _go(REELS if not law.settled() else BACK)

func _runs(to: Vector3, delta: float) -> void:
    p.play("run")
    _moves(to, RUN, delta)
    p.clips.speed_scale = clampf(fast / MADE, .6, 1.1)

func _moves(to: Vector3, top: float, delta: float) -> void:
    var way: Vector3 = law.way(p, to)
    p.rotation.y = lerp_angle(p.rotation.y, atan2(way.x, way.z), 1. - exp(-delta * 7.))
    fast = move_toward(fast, top, delta * 7.)
    p.travel = Vector3(sin(p.rotation.y), 0, cos(p.rotation.y)) * fast
    p.global_position = law.clear_of(p, p.global_position + p.travel * delta)
    p.settle()

## It is all as it was before, wherever he had got to.
func over() -> void:
    p.scare = null
    p.travel = Vector3.ZERO
    p.clips.speed_scale = 1.
    p.get_child(0).basis = Basis.IDENTITY
    p.solid.get_child(0).set_deferred("disabled", false)
    if not law.doors.room:
        p.global_position = home
        p.rotation.y = home_way
        p.play("idle")
