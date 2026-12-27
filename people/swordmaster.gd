extends "res://people/person.gd"
## Drills on his own, and fights whoever comes at him with a sword. His sword is simulated like the player's: he only
## says where he wants it, so a block really stops it and a good knock really throws it aside.
## He comes with one cut, or with two or three on end, and only the last of them leaves him open to such a knock. Now and
## then he puts all his weight behind one: a sword does not stop that, a shield does, and it is best not to be there.

const Feel := preload("res://combat/feel.gd")
const Blade := preload("res://combat/blade.gd")
const Fighter := preload("fighter.gd")

enum {DRILL, READY, RAISE, STRIKE, RETURN, PARRY, CHECKED, REEL, LEAVE}

# The five cuts, from where he stands: where the grip is and which way the blade points when he has raised it and when it
# lands, and what the body does. `low` is how far under the eyes he aims. Left is +x, forward is +z.
const CUTS := {
    "high": {"grip": Vector3(-.13, 1.62, .04), "way": Vector3(-.16, .70, -.70), "land": Vector3(-.05, 1.36, .47), "low": -.04,
        "raise": [Vector3(-3, -32, 0), Vector3(-8, -12, 0)], "strike": [Vector3(6, -14, 0), Vector3(14, 4, 0)], "after": [Vector3(8, -10, 0), Vector3(18, 6, 0)],
        "elbows": [Vector3(.5, -.5, .7), Vector3(-1, -.15, .1)], "drop": -.42},
    "right": {"grip": Vector3(-.27, 1.50, -.03), "way": Vector3(-.62, .62, -.48), "land": Vector3(-.05, 1.27, .47), "low": .17,
        "raise": [Vector3(0, -40, 0), Vector3(-3, -22, 4)], "strike": [Vector3(5, -14, 0), Vector3(10, 2, 0)], "after": [Vector3(6, 0, 0), Vector3(14, 20, -4)],
        "elbows": [Vector3(.2, -.5, .85), Vector3(-.9, -.35, -.45)], "drop": -.30},
    "left": {"grip": Vector3(.15, 1.50, .13), "way": Vector3(.66, .62, -.42), "land": Vector3(-.05, 1.27, .46), "low": .17,
        "raise": [Vector3(0, 2, 0), Vector3(-2, 32, -4)], "strike": [Vector3(5, -14, 0), Vector3(10, -2, 0)], "after": [Vector3(6, -30, 0), Vector3(14, -22, 4)],
        "elbows": [Vector3(.9, -.3, -.2), Vector3(-.45, -.2, .85)], "drop": -.30},
    "right_low": {"grip": Vector3(-.33, 1.20, .02), "way": Vector3(-.84, .10, -.52), "land": Vector3(-.06, 1.14, .47), "low": .52,
        "raise": [Vector3(3, -42, 0), Vector3(3, -24, 4)], "strike": [Vector3(6, -12, 0), Vector3(12, 4, 0)], "after": [Vector3(6, 4, 0), Vector3(12, 24, 0)],
        "elbows": [Vector3(.2, -.8, .6), Vector3(-.8, -.4, -.6)], "drop": -.02},
    "left_low": {"grip": Vector3(.20, 1.18, .13), "way": Vector3(.86, .08, -.48), "land": Vector3(-.05, 1.14, .46), "low": .52,
        "raise": [Vector3(3, 6, 0), Vector3(3, 34, -4)], "strike": [Vector3(6, -14, 0), Vector3(12, -2, 0)], "after": [Vector3(6, -34, 0), Vector3(12, -24, 0)],
        "elbows": [Vector3(.8, -.4, -.5), Vector3(-.5, -.5, .8)], "drop": -.02},
}
# What comes easily after each of them.
const FLOW := {"high": ["left_low", "right_low"], "right": ["left", "left_low"], "left": ["right", "right_low"], "right_low": ["left", "high"], "left_low": ["right", "high"]}
# How somebody fights: how long he winds up, how often it is one, two or three cuts, how often one with all his weight, how
# often he shows one side and takes the other, how many blows he tries to stop, how often he answers at once, how long he
# waits, how often a hit does not keep him from his cut, how much his sword weighs, and how long he needs after three.
const STYLE := {"wind": 1., "chains": [.42, .36, .22], "heavy": .16, "feint": .10, "parries": Feel.PARRIES, "riposte": Feel.RIPOSTE, "rest": Feel.REST, "poise": .25, "heft": 1.5, "spent": 1.}
# Where he puts it to stop a blow from above, from his left and from his right.
const COVERS := {
    "high": {"grip": Vector3(-.27, 1.70, .30), "way": Vector3(.93, .24, .16), "body": [Vector3(0, -18, 0), Vector3(-3, -2, 0)], "elbows": [Vector3(.3, -.6, .8), Vector3(-.9, -.4, .1)]},
    "left": {"grip": Vector3(.17, 1.12, .36), "way": Vector3(.10, .95, .22), "body": [Vector3(2, 0, 0), Vector3(4, 16, 0)], "elbows": [Vector3(.8, -.5, -.3), Vector3(-.6, -.6, .3)]},
    "right": {"grip": Vector3(-.33, 1.14, .30), "way": Vector3(-.12, .95, .20), "body": [Vector3(2, -34, 0), Vector3(4, -16, 0)], "elbows": [Vector3(.4, -.8, .5), Vector3(-.8, -.5, -.4)]},
}
const ARM := .60 # from the shoulder to the grip
const GUARD := {"grip": Vector3(-.09, 1.05, .31), "way": Vector3(.05, .72, .69), "body": [Vector3(2, -24, 0), Vector3(6, -6, 0)], "elbows": [Vector3(.8, -.55, -.2), Vector3(-.85, -.4, -.35)]}
# Thrown aside: open to whichever side the sword went.
const THROWN := {"body": [Vector3(-8, -22, 0), Vector3(-20, 0, 0)], "elbows": [Vector3(.8, -.3, -.4), Vector3(-.9, -.2, -.3)]}

var post := Vector3.INF # where he stands when he has nobody to fight
var home_facing := 0.
var ring := Vector3.INF # the middle of the sparring ring, and
var ring_wide := 3.6 # how far from it he may go
var foe: RefCounted # the player's sword, while it is in a hand
var fighter: Fighter
var sword := Blade.new()
var bare := true # and it is in his hand. Without it he can still be hit
var state := DRILL
var since := 0.
var rest := 1.2
var cut: Dictionary
var cut_name := ""
var last_cut := ""
var aim_at := Vector3.ZERO
var landed := false # this cut has met something
var cover := ""
var cover_after := 0.
var judged := false # he has made up his mind about this blow of yours
var circle := 1.
var circle_for := 2.
var travel := Vector3.ZERO
var lunge := 0.
var shaken := [Vector3.ZERO, Vector3.ZERO] # how far he is bent by blows, and how fast that changes
var body_now: Array[Vector3] = [Vector3(2, -24, 0), Vector3(6, -6, 0)]
var elbows_now: Array[Vector3] = [Vector3(.8, -.55, -.2), Vector3(-.85, -.4, -.35)]
var grip_now := Transform3D.IDENTITY # where he wants the sword, seen from himself
var wait := 3.
var hiss := false
var winded := 0. # the sword sinks for a moment after a good hit
var thrown_to := 1. # the side it went, 1 is his left
var harm := 0. # what a cut of his costs you. With a wooden sword it only leaves a bruise
var style := STYLE
var chain := 1 # cuts still to come, with this one
var opening := true # this is the first of them
var heavy := false
var feints := false
var spent := false # he has thrown himself into it and has to gather himself
var worn := 0. # 0 is fresh and 1 is all but dead
var stung := 9. # seconds since a hit last stopped him
var gleam: MeshInstance3D
var gleams := 9.
var throat := AudioStreamPlayer3D.new()
signal swung

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    add_to_group(&"fighters")
    fighter = _limbs()
    fighter.ground = world.height_at
    fighter.influence = 0.
    fighter.active = false
    skeleton.add_child(fighter)
    skeleton.move_child(fighter, look.get_index())
    throat.unit_size = 6.
    throat.max_distance = 60.
    throat.position.y = 1.6
    add_child(throat)
    sword.wrist = Feel.HIS_WRIST
    sword.hand = Feel.HIS_HAND
    sword.lead = 1.
    grip_now = _held(GUARD.grip, GUARD.way, Vector3(1, .1, -.1))

## What moves his arms and legs in a fight.
func _limbs() -> Fighter:
    return Fighter.new()

func fighting() -> bool:
    return state != DRILL

func busy() -> bool:
    return fighting()

## The sword is in his hands and can hit and be hit.
func armed() -> bool:
    return state != DRILL and fighter.influence > .95

func to_strike() -> bool:
    return state == STRIKE and not landed

static func _held(grip: Vector3, way: Vector3, palm: Vector3) -> Transform3D:
    var y := way.normalized()
    var z := (palm - y * palm.dot(y)).normalized()
    return Transform3D(Basis(y.cross(z), y, z), grip)

func act(delta: float) -> void:
    if post == Vector3.INF:
        post = global_position
        home_facing = rotation.y
        if ring == Vector3.INF:
            ring = post
    since += delta
    var inside := Vector2(player.global_position.x - ring.x, player.global_position.z - ring.z).length() < ring_wide + .8
    var wanted := foe != null and inside
    if state == DRILL:
        _drill(delta, wanted)
        return
    if state == LEAVE and since > .3 and Vector2(post.x - global_position.x, post.z - global_position.z).length() < .12:
        # Back in his place: lower the sword and be as he was.
        fighter.influence = move_toward(fighter.influence, 0., delta * 2.)
        play("idle")
        if fighter.influence <= 0.:
            fighter.active = false
            fighter.standing = false
            _go(DRILL)
            return
    else:
        fighter.influence = move_toward(fighter.influence, 1., delta * 2.2)
    if not wanted and state in [READY, RETURN]:
        _go(LEAVE)
    elif wanted and state == LEAVE:
        play("guard")
        rest = 1.
        _go(READY)
    _fight(delta, wanted)

func _go(to: int) -> void:
    state = to
    since = 0.

func _on_guard() -> void:
    play("guard")
    fighter.active = true
    fighter.plant(global_transform)
    sword.place(global_transform * grip_now)
    fighter.sword = sword.pose()
    rest = 1.1
    _go(READY)

func _drill(delta: float, wanted: bool) -> void:
    if wanted:
        _on_guard()
        return
    var to := player.global_position - global_position
    var close := away < 4.5
    var want := atan2(to.x, to.z) if close else home_facing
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
        var one: String = cuts.pick_random()
        play(one)
        clips.queue("guard")
        wait = clips.get_animation(one).length + randf_range(1.2, 3.)
    else:
        play("guard" if clips.current_animation == "idle" or not cuts else "idle")
        wait = randf_range(2., 5.)

func _fight(delta: float, wanted: bool) -> void:
    var eyes := player.global_position
    var to := eyes - global_position
    to.y = 0.
    var far := to.length()
    var way := to / maxf(far, .01)
    # He turns to you, but not while the sword is coming down.
    var turning := 9. if state in [READY, RAISE, PARRY, RETURN] else (1.5 if state == STRIKE else 3.)
    if state != LEAVE:
        rotation.y = lerp_angle(rotation.y, atan2(way.x, way.z), 1. - exp(-delta * turning))
    var walk := Vector3.ZERO
    var body: Array = GUARD.body
    var elbows: Array = GUARD.elbows
    var hold := _held(GUARD.grip, GUARD.way, Vector3(1, .1, -.1))
    var ease := 9. # how quickly the body goes where it should
    match state:
        READY:
            hold.origin += Vector3(.014 * sin(since * 1.7), .010 * sin(since * 2.3) - .10 * worn, .010 * cos(since * 1.9))
            walk = _footwork(delta, far, way)
            _watch()
            rest -= delta * lerpf(1., .62, worn)
            if rest <= 0. and wanted and far < Feel.STAND_OFF + .35 and armed():
                _choose()
        RAISE:
            var wind := _wind()
            var k := smoothstep(0., wind, since)
            var up := _held(cut.grip, cut.way, cut.palm)
            body = cut.raise
            if heavy:
                # Further back and further round than for any other.
                up.origin += Vector3(cut.grip.x * .35, .10, -.10)
                body = [(cut.raise[0] as Vector3) * 1.35 + Vector3(-5, 0, 0), (cut.raise[1] as Vector3) * 1.4 + Vector3(-9, 0, 0)]
            hold = grip_now.interpolate_with(up, 1. - exp(-delta * (lerpf(5., 15., k) if opening and not heavy else (lerpf(3., 9., k) if heavy else 17.))))
            elbows = cut.elbows
            walk = way * clampf((far - Feel.STAND_OFF + .12) * 2.4, -.7, 1.1 if opening else 2.1)
            ease = 5. if heavy else (7. if opening else 13.)
            if feints and since > wind * .66:
                # It was never going to come from there.
                feints = false
                opening = false
                begin(FLOW[cut_name].pick_random())
                hold = grip_now
            elif since > wind + (Feel.HEAVY_HANG if heavy else (Feel.HANG if chain <= 1 else .03)):
                aim_at = _target(eyes)
                lunge = clampf(far - Feel.HITS_AT, 0., Feel.LUNGE + (Feel.HEAVY_LUNGE if heavy else 0.))
                landed = false
                hiss = false
                _go(STRIKE)
        STRIKE:
            # Follow you a little for the first half. A heavy one goes where it was sent.
            if since < Feel.SWING * .5 and not heavy:
                aim_at = aim_at.lerp(_target(eyes), 1. - exp(-delta * 14.))
            var s := pow(since / Feel.SWING, 1.75)
            if since > Feel.SWING:
                s = 1. + (since - Feel.SWING) / Feel.SWING * 1.5
            hold = _swing(s)
            var a: Array = cut.strike if s < 1. else cut.after
            body = a
            elbows = GUARD.elbows
            ease = 15.
            # He comes in with the cut and is there when it lands.
            var on := clampf(since / Feel.SWING, 0., 1.)
            walk = way * lunge * 6. * on * (1. - on) / Feel.SWING
            travel = walk
            if since > Feel.SWING * .45 and not hiss:
                hiss = true
                swung.emit()
            if since > Feel.SWING + Feel.FOLLOW:
                if not _next_cut(far):
                    rest = randf_range(style.rest[0], style.rest[1])
                    spent = spent or heavy
                    _go(RETURN)
        RETURN:
            var takes: float = Feel.RECOVER * (1. if not spent else (Feel.HEAVY_COSTS if heavy else 1.6) * style.spent) * lerpf(1., 1.35, worn)
            if spent:
                # Bent over what he has just done, with the sword down.
                hold = _held(Vector3(-.10, .86, .40), Vector3(.10, .05, 1.), Vector3(1, .1, -.1)).interpolate_with(hold, smoothstep(.55, 1., since / takes))
                body = [Vector3(10, -12, 0), Vector3(22, 0, 0)] if since < takes * .6 else body
            hold = grip_now.interpolate_with(hold, 1. - exp(-delta * lerpf(3., 12., clampf(since / takes, 0., 1.))))
            walk = _footwork(delta, far, way) * clampf(since / takes, .2, 1.) * (0. if spent else 1.)
            ease = 6.
            if since > takes:
                judged = false
                spent = false
                heavy = false
                _go(READY)
        PARRY:
            var c: Dictionary = COVERS[cover]
            if since < cover_after:
                hold = grip_now
            else:
                hold = grip_now.interpolate_with(_held(c.grip, c.way, Vector3(1, .1, -.1) if cover != "high" else Vector3(.1, .2, -1.)), 1. - exp(-delta * 26.))
                body = c.body
                elbows = c.elbows
                ease = 16.
            walk = -way * (.7 if far < Feel.STAND_OFF else 0.)
            if since > cover_after + .55 and (foe == null or _tip_speed() < 4.):
                if landed and randf() < style.riposte * (1. - .4 * worn) and far < Feel.STAND_OFF + .3:
                    _choose()
                else:
                    rest = maxf(rest, .35)
                    _go(RETURN)
        CHECKED:
            # The arms give and gather again.
            var stops: float = Feel.CHECKED if not heavy else Feel.HEAVY_STOPPED
            hold = grip_now.interpolate_with(hold, 1. - exp(-delta * 9. * smoothstep(.08, stops, since)))
            ease = 7.
            walk = -way * .5 * smoothstep(.1, .3, since)
            if chain > 1 and since > Feel.GATHERS and _next_cut(far):
                pass
            elif since > stops:
                rest = randf_range(.35, 1.1) * (style.rest[0] / Feel.REST[0])
                heavy = false
                _go(RETURN)
        REEL:
            var k := smoothstep(.45, 1., since / Feel.REELING)
            var wide := _held(Vector3(.36 * thrown_to - .04, 1.20, .16), Vector3(.86 * thrown_to, .30, -.30), Vector3(.2, .9, .3) * thrown_to + Vector3(.3, 0, 0))
            hold = grip_now.interpolate_with(wide.interpolate_with(hold, k), 1. - exp(-delta * 11.))
            var turned := Vector3(0, 26, -7) * thrown_to * (1. - k)
            body = [(THROWN.body[0] as Vector3).lerp(GUARD.body[0], k) + turned * .5, (THROWN.body[1] as Vector3).lerp(GUARD.body[1], k) + turned]
            ease = 10.
            elbows = THROWN.elbows
            walk = -way * 1.0 * exp(-since * 3.)
            if since > Feel.REELING:
                rest = randf_range(.5, 1.3)
                _go(RETURN)
        LEAVE:
            hold = grip_now.interpolate_with(_held(Vector3(-.17, .92, .24), Vector3(.12, -.35, .93), Vector3(1, .1, -.1)), 1. - exp(-delta * 4.))
            var back := post - global_position
            back.y = 0.
            walk = back.limit_length(1.) * 1.1
            var look_to := atan2(back.x, back.z) if back.length() > .6 else home_facing
            rotation.y = lerp_angle(rotation.y, look_to, 1. - exp(-delta * 3.))
            body = [Vector3(1, -10, 0), Vector3(3, -3, 0)]
            ease = 4.
    sword.strength = 1.
    if state == CHECKED:
        sword.strength = lerpf(.12, 1., smoothstep(.05, Feel.CHECKED if chain <= 1 else Feel.GATHERS, since))
    elif state == REEL:
        sword.strength = lerpf(.18, 1., smoothstep(.0, .5, since))
    sword.heft = (Feel.HEAVY_HEFT if heavy else (style.heft if chain <= 1 else maxf(style.heft, 2.2))) if state == STRIKE else (1.5 if state == PARRY else 1.)
    stung += delta
    _gleam(delta)
    _move(walk, delta)
    var soft := 1. - exp(-delta * ease)
    for i in 2:
        body_now[i] = body_now[i].lerp(body[i], soft)
        elbows_now[i] = elbows_now[i].lerp(elbows[i], soft)
    _shake(delta)
    _pose(hold, delta)

## Where a cut is meant to land: on the player, as low as this one goes.
func _target(eyes: Vector3) -> Vector3:
    return eyes - Vector3.UP * (cut.low + .06)

## The sword on its way, `s` of the way to landing. Beyond 1 it carries on.
func _swing(s: float) -> Transform3D:
    var there := global_transform.affine_inverse() * aim_at
    var land: Vector3 = cut.land
    land.y += clampf((there.y - (1.65 - cut.low - .06)) * .6, -.25, .15)
    var a: Vector3 = (cut.way as Vector3).normalized()
    var b := (there - land).normalized()
    var axis := a.cross(b).normalized()
    var whole := a.angle_to(b)
    var y := a.rotated(axis, whole * minf(s, 1.) + maxf(s - 1., 0.) * 1.5)
    # The hands lead and the blade comes after.
    var early := sin(minf(s, 1.) * PI * .5)
    var grip := (cut.grip as Vector3).lerp(land, early)
    if s > 1.:
        grip += (axis.cross(b) * .22 - Vector3(0, 0, .10)) * minf(s - 1., 1.) + Vector3.UP * cut.drop * .4 * minf(s - 1., 1.)
    return Transform3D(Basis(y.cross(axis), y, axis), grip)

## What he will do now, all of it, before the first of it can be seen.
func _choose() -> void:
    spent = false
    opening = true
    feints = false
    chain = 1
    heavy = randf() < style.heavy * lerpf(1., .6, worn)
    if heavy:
        begin(["high", "high", "right", "left"].pick_random())
        return
    var r := randf() * lerpf(1., .75, worn)
    if r > style.chains[0]:
        chain = 2 if r < style.chains[0] + style.chains[1] else 3
    feints = randf() < style.feint
    var names := CUTS.keys()
    names.erase(last_cut)
    begin(names.pick_random())

## On with it, if there is more to come and you are still there.
func _next_cut(far: float) -> bool:
    if chain <= 1 or far > Feel.STAND_OFF + Feel.COMES_ON:
        chain = 1
        return false
    chain -= 1
    opening = false
    # After three he is out of breath.
    spent = spent or chain == 1 and style.spent > 1.
    begin(FLOW[cut_name].pick_random())
    return true

## How long he takes to raise it, this time.
func _wind() -> float:
    var slow: float = style.wind * lerpf(1., 1.30, worn)
    if heavy:
        return Feel.HEAVY_WIND * sqrt(slow)
    return Feel.WIND_UP * slow * (1. if opening else (Feel.NEXT if chain > 1 else Feel.LAST))

func begin(name_: String) -> void:
    cut_name = name_
    last_cut = name_
    cut = CUTS[name_].duplicate()
    # The blade turns in one plane from here to where it lands, edge first.
    var b: Vector3 = (Vector3(0, 1.65 - cut.low - .06, Feel.HITS_AT) - cut.land).normalized()
    cut.palm = (cut.way as Vector3).cross(b).normalized()
    _go(RAISE)
    # The light runs along the blade when the last one is coming: that is the one to knock aside.
    if chain == 1 and not heavy and not feints:
        gleams = -.10 if opening else 0.
    if heavy:
        _cry("roar", 2, 3.)
    elif opening or chain == 1:
        _cry("heave", 3, -3. if chain == 1 else -8.)

func _cry(what: String, many: int, loud := 0.) -> void:
    throat.stream = load("res://people/sound/%s_%d.wav" % [what, randi() % many])
    throat.pitch_scale = randf_range(.93, 1.07) * {"bandit_a": .92, "bandit_c": 1.08}.get(kind, 1.)
    throat.volume_db = loud
    throat.play()

## A glint on his sword.
func _gleam(delta: float) -> void:
    gleams += delta
    var on := clampf(1. - absf(gleams - .11) / .11, 0., 1.)
    if on > 0. and not gleam:
        gleam = MeshInstance3D.new()
        var quad := QuadMesh.new()
        quad.size = Vector2.ONE * .30
        gleam.mesh = quad
        var m := ShaderMaterial.new()
        m.shader = preload("gleam.gdshader")
        gleam.material_override = m
        gleam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        gleam.top_level = true
        add_child(gleam)
    if gleam:
        gleam.visible = on > 0.
        if on > 0.:
            gleam.global_transform = Transform3D(Basis.IDENTITY, sword.point(lerpf(.25, .80, clampf(gleams / .22, 0., 1.))))
            (gleam.material_override as ShaderMaterial).set_shader_parameter("much", on)

func _footwork(delta: float, far: float, way: Vector3) -> Vector3:
    circle_for -= delta
    if circle_for < 0.:
        circle = [-1., 1., 0.].pick_random()
        circle_for = randf_range(1.2, 3.)
    var out := far - Feel.STAND_OFF
    var walk := Vector3.ZERO
    if out > .14:
        walk = way * minf(out * 2.4, 1.) * Feel.WALK * lerpf(1., .65, worn)
    elif out < -.14:
        # He gives ground, but slowly enough that stepping in on him works.
        walk = -way * minf(-out * 2.4, 1.) * (Feel.GIVES_CLOSE if far < Feel.TOO_CLOSE else Feel.GIVES)
    return walk + way.cross(Vector3.UP) * circle * Feel.CIRCLE

func _move(walk: Vector3, delta: float) -> void:
    travel = travel.lerp(walk, 1. - exp(-delta * (60. if state == STRIKE else 7.)))
    var next := global_position + travel * delta
    var out := Vector2(next.x - ring.x, next.z - ring.z)
    if out.length() > ring_wide:
        out = out.normalized() * ring_wide
        next.x = ring.x + out.x
        next.z = ring.z + out.y
    var went := (next - global_position) / maxf(delta, .001)
    global_position = next
    settle()
    fighter.going = Vector3(went.x, 0, went.z)
    fighter.walk(global_transform, delta)

func _pose(hold: Transform3D, delta: float) -> void:
    grip_now = hold
    winded = move_toward(winded, 0., delta * 1.9)
    if winded > 0.:
        var sink := smoothstep(0., .7, winded)
        hold = Transform3D(Basis(Vector3.RIGHT, .75 * sink) * hold.basis, hold.origin - Vector3(0, .13, .04) * sink)
    sword.aim(global_transform * hold)
    var b := body_now[0]
    var s := body_now[1]
    var sway := sin(Time.get_ticks_msec() * .0021)
    fighter.pelvis = b + shaken[0] * .35
    fighter.spine = s + shaken[0] + Vector3(.8 * sway, 0, 0)
    var chest := fighter.pelvis + fighter.spine
    fighter.head = Vector3(-(b.x + s.x) * .8, -chest.y, -(b.z + s.z) * .6) + shaken[0] * .45
    var deep := {READY: -.075, RAISE: -.095, STRIKE: -.135, PARRY: -.11, REEL: -.06, LEAVE: -.02}.get(state, -.085) as float
    var push := {RAISE: -.03, STRIKE: .10, REEL: -.10, PARRY: -.03}.get(state, 0.) as float
    fighter.hip = fighter.hip.lerp(Vector3(0, deep, push + .015), .16)
    fighter.elbow = elbows_now

## The sword has been moved by what it met, so the hands go with it.
func follow_sword() -> void:
    # He does not let go of it: it is never further away than his arm is long.
    if not fighter.joints.is_empty():
        var arm: Vector3 = sword.at - fighter.joints.shoulder_r
        var long := arm.length()
        if long > ARM:
            var way := arm / long
            sword.at -= way * (long - ARM)
            sword.speed -= way * maxf(sword.speed.dot(way), 0.)
    fighter.sword = sword.pose()

func _shake(delta: float) -> void:
    var x: Vector3 = shaken[0]
    var v: Vector3 = shaken[1]
    v += (-x * 88. - v * 10.) * delta
    x += v * delta
    shaken = [x, v]

func _tip_speed() -> float:
    return foe.speed_at(foe.point(Blade.TIP)).length()

## Does he see a blow coming, and what does he do about it?
func _watch() -> void:
    if foe == null:
        return
    var tip: Vector3 = foe.point(Blade.TIP * .85)
    var v: Vector3 = foe.speed_at(tip)
    var chest := global_position + Vector3.UP * 1.35
    if v.length() < 3.:
        judged = false
        return
    if judged or v.length() < 4.5:
        return
    var soon := tip + v * .16
    if minf(soon.distance_to(chest), tip.distance_to(chest)) > 1.15 or v.dot(chest - tip) < 0.:
        return
    judged = true
    # Just after a hit he expects the next.
    var ready: float = style.parries * (1. - .5 * worn)
    if randf() > (lerpf(ready, 1., .65) if stung < 2.4 else ready):
        return
    var side := global_transform.affine_inverse() * (tip + v * .05)
    cover = "high" if side.y > 1.72 and absf(side.x) < .42 else ("left" if side.x > 0. else "right")
    cover_after = Feel.SEES * randf_range(.7, 1.2)
    landed = false
    _go(PARRY)

## His sword met yours at `p`, yours moving at `against` metres a second into his. True if you threw it aside.
func met(against: float, thrown: Vector3) -> bool:
    if state == STRIKE and not landed:
        if heavy:
            return false # it does not even slow down
        landed = true
        if chain <= 1 and against > Feel.BEAT and since > Feel.SWING * .25:
            sword.speed += thrown * 1.2
            shaken[1] += _bent(thrown.normalized(), 260.)
            thrown_to = 1. if (global_basis.inverse() * thrown).x > 0. else -1.
            _go(REEL)
            return true
        _go(CHECKED)
    elif state == PARRY:
        landed = true
    elif state == RAISE and against > Feel.BEAT * 1.6:
        # Struck out of his hands before he could use it.
        _go(CHECKED)
    return false

## His cut met a shield, which came towards it at `against`. True if that threw his sword aside.
func shielded(against: float) -> bool:
    landed = true
    if not heavy and chain <= 1 and against > Feel.BEAT * .55:
        thrown_to = 1. if randf() < .5 else -1.
        shaken[1] += Vector3(-200., 0, 0)
        _go(REEL)
        return true
    if heavy:
        chain = 1
        shaken[1] += Vector3(-150., 0, 0)
    _go(CHECKED)
    return false

## His cut landed on the player.
func struck_him() -> void:
    landed = true
    chain = 1
    heavy = false
    rest = randf_range(.8, 1.6)
    _go(CHECKED)

## A push in the world as pitch, yaw and roll of his body.
func _bent(way: Vector3, much: float) -> Vector3:
    var w := global_basis.inverse() * way
    return Vector3(w.z, w.x * .6, -w.x) * much

## A blow landed on him.
func hurt(where: String, way: Vector3, fast: float, _edge := 0.) -> void:
    if state == DRILL:
        # Struck out of nowhere: on guard at once.
        _on_guard()
        fighter.influence = 1.
    var hard := clampf(fast / 9., .35, 1.3)
    shaken[1] += _bent(way, 500. * hard) * (1. if where in ["head", "chest", "shoulder"] else .5)
    travel += Vector3(way.x, 0, way.z) * 1.9 * hard
    if state == REEL or state == RETURN and spent:
        # Open as he is, he has to take it.
        winded = clampf(hard, .5, 1.)
        return
    if stung < Feel.HARDENED:
        # He will not be hit like that all day: up with the sword and out of it.
        travel += Vector3(way.x, 0, way.z) * .9
        if state in [READY, RETURN, CHECKED]:
            var side := global_basis.inverse() * way
            cover = "right" if side.x > 0. else "left"
            cover_after = .05
            landed = true
            _go(PARRY)
        return
    if state == RAISE and where != "head" and randf() < style.poise + (.35 if heavy else 0.):
        return # it hurts, and he goes on
    winded = clampf(hard, .5, 1.)
    if state in [READY, RAISE, RETURN, PARRY] or (state == STRIKE and since < Feel.SWING * .4):
        rest = maxf(rest, .8)
        chain = 1
        heavy = false
        spent = false
        stung = 0.
        _go(CHECKED)

## What of him can be hit: [name, one end, other end, how thick].
func body() -> Array:
    var j := fighter.joints
    if not fighter.active:
        # He is only moving as his clip does: ask the bones.
        j = {}
        for part: Array in [["head", "head"], ["neck", "neck_01"], ["belly", "pelvis"], ["chest", "spine_03"], ["shoulder", "upperarm"], ["elbow", "lowerarm"], ["hand", "hand"], ["hip", "thigh"], ["knee", "calf"], ["foot", "foot"]]:
            for side: String in (["_l", "_r"] if part[0] in ["shoulder", "elbow", "hand", "hip", "knee", "foot"] else [""]):
                j[part[0] + side] = skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone(part[1] + side)).origin
        j.head += Vector3.UP * .10
        j.chest += Vector3.UP * .16
    if j.is_empty():
        return []
    return [
        ["head", j.head, j.neck, .115], ["chest", j.chest, j.belly, .165], ["shoulder", j.shoulder_l, j.shoulder_r, .10],
        ["arm", j.shoulder_l, j.elbow_l, .06], ["arm", j.shoulder_r, j.elbow_r, .06], ["arm", j.elbow_l, j.hand_l, .05], ["arm", j.elbow_r, j.hand_r, .05],
        ["leg", j.hip_l, j.knee_l, .085], ["leg", j.hip_r, j.knee_r, .085], ["leg", j.knee_l, j.foot_l, .06], ["leg", j.knee_r, j.foot_r, .06],
    ]
