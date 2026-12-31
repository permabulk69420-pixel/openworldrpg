extends "res://people/swordmaster.gd"
## One of the men in the camp by the lake. He sits by the fire or walks up and down, and tells whoever comes near to go away.
## Whoever does not go, or hits one of them, has them all against him. He fights as the swordmaster does, but with iron, and
## he can be killed. They come at one at a time, more or less.

enum {CALM, WARN, CHASE, FIGHT, HOME, DEAD, RUN, AWAY}
const RUNS := 3.2 # metres a second of his clips, as they were made
const WALKS := 1.1
const NEAR_ENOUGH := 3.4 # from here on he fights on his feet, and does not run
# Each in his own way, by the measure of the swordmaster's STYLE. `life` is how much he can take.
const WAYS := {
    # Slow and strong. He pushes through a weak block, and a hit seldom stops him.
    "bandit_a": {"wind": 1.18, "chains": [.62, .38, 0.], "heavy": .42, "feint": 0., "parries": .35, "riposte": .25, "rest": [1.0, 2.1], "poise": .70, "heft": 3.2, "spent": 1., "life": 1.35},
    # Careful. He waits, stops most of what comes, answers it, and does not always strike where he looks.
    "bandit_b": {"wind": .96, "chains": [.38, .40, .22], "heavy": .08, "feint": .32, "parries": .86, "riposte": .72, "rest": [1.0, 2.2], "poise": .15, "heft": 1.5, "spent": 1., "life": 1.},
    # Young. Many quick cuts, no cover, and then no breath.
    "bandit_c": {"wind": .80, "chains": [.14, .36, .50], "heavy": .04, "feint": 0., "parries": .22, "riposte": .20, "rest": [.45, 1.1], "poise": .05, "heft": 1.2, "spent": 1.5, "life": .80},
    # Slow, tired and no fighter: the first that somebody new to it meets.
    "bandit_d": {"wind": 1.22, "chains": [.78, .22, 0.], "heavy": .10, "feint": 0., "parries": .24, "riposte": .15, "rest": [1.3, 2.7], "poise": .05, "heft": 1.4, "spent": 1.3, "life": .80},
}
const KEY := Vector3(-.265, .04, .04) # where that is, from the middle of his hips
const GIVES_UP := .38 # the last of them runs when he has less left than this

var camp: Node3D # camp.gd, or law.gd for a guard
var iron_kind := &"messer" # what he fights with
var mood: int = CALM
var mood_for := 0.
var life := 1.
var place := Vector3.ZERO # his, in the camp, and
var place_way := 0. # which way he looks there
var does := "sit"
var beat := PackedVector3Array() # where he walks up and down
var next := 0
var pause := 3.
var in_hand: BoneAttachment3D
var at_hip: BoneAttachment3D
var irons: Array[ShaderMaterial] = []
var key: BoneAttachment3D # at his belt, if he is the one who has it
var fell := 0.
var fell_way := -1. # -1 on his back, 1 on his face
var died := 0
var robbed := false
var speed_now := 0.
var turned := false # he has had his blow of this turn
var quietly := false # he fell without a word

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    style = WAYS.get(name_, STYLE)
    life = style.get("life", 1.)
    harm = 1.
    hours = Vector2(-1., 25.)
    for clip in ["sit", "search", "run"]:
        if clips.has_animation(clip):
            clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    fighter.influence = 0.
    # The same knife hangs in his hand and at his hip, and one of the two is seen.
    in_hand = _iron("hand_r", _grip())
    var s := "pelvis"
    var rest := skeleton.get_bone_global_rest(skeleton.find_bone(s))
    var y := Vector3(.12, -.86, -.50).normalized()
    var x := Vector3(0, -.50, .86)
    x = (x - y * x.dot(y)).normalized()
    at_hip = _iron(s, rest.affine_inverse() * Transform3D(Basis(x, y, x.cross(y)), rest.origin + Vector3(.215, .06, .10)))
    in_hand.visible = false

func _iron(bone: String, at: Transform3D) -> BoneAttachment3D:
    var on := BoneAttachment3D.new()
    skeleton.add_child(on)
    on.bone_name = bone
    var iron: Node3D = load("res://combat/%s.glb" % iron_kind).instantiate()
    iron.transform = at
    on.add_child(iron)
    var m: ShaderMaterial = preload("res://combat/combat.gd").paint_of(iron_kind)
    irons.append(m)
    for mesh: MeshInstance3D in iron.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = m
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 45.
    return on

## The key to their chest hangs at his belt, its ring uppermost.
func keeps_key() -> void:
    key = BoneAttachment3D.new()
    skeleton.add_child(key)
    key.bone_name = "pelvis"
    var m := ShaderMaterial.new()
    m.shader = preload("res://things/thing.gdshader")
    m.set_shader_parameter("albedo", load("res://things/things_albedo.jpg"))
    m.set_shader_parameter("shine", .35)
    m.set_shader_parameter("tint", Vector3.ONE * 1.8)
    irons.append(m)
    var it: Node3D = preload("res://things/things.gd").model(&"key", m)
    var rest := skeleton.get_bone_global_rest(skeleton.find_bone("pelvis"))
    var y := Vector3(-.30, -.95, .02).normalized()
    var x := (Vector3(.10, 0, .99) - y * Vector3(.10, 0, .99).dot(y)).normalized()
    it.transform = rest.affine_inverse() * Transform3D(Basis(x, y, x.cross(y)), rest.origin + KEY)
    key.add_child(it)

func has_key() -> bool:
    return key != null and key.visible

## How a grip lies in his right hand, by the same measure as fighter.gd closes the hand on it.
func _grip() -> Transform3D:
    var held: Dictionary = fighter.hands["r"]
    var rest := skeleton.get_bone_global_rest(skeleton.find_bone("hand_r"))
    var inside := rest.basis.orthonormalized().inverse()
    return Transform3D(inside * (held.hold as Basis).transposed(), inside * (held.centre as Vector3))

func fighting() -> bool:
    return mood == FIGHT and fighter.active

func armed() -> bool:
    return mood == FIGHT and fighter.influence > .95

func reachable() -> bool:
    return alive()

## He has not noticed anybody.
func unaware() -> bool:
    return mood == CALM or mood == HOME

## In the middle of an attack, which may be three cuts long.
func busy_with_it() -> bool:
    return mood == FIGHT and state in [RAISE, STRIKE] or chain > 1

## He fights from far off, and takes nobody's turn.
func far_off() -> bool:
    return false

func alive() -> bool:
    return mood != DEAD and mood != AWAY

func say(which: int) -> void:
    var lines: Array = preload("res://talk/folk.gd").MORE[kind]
    throat.stream = load(preload("res://talk/folk.gd").voice(kind, lines[which]))
    throat.pitch_scale = 1.
    throat.volume_db = 2.
    throat.play()

func feel(what: int) -> void:
    if mood == what or mood == DEAD or mood == AWAY or mood == RUN and what in [WARN, CHASE, FIGHT]:
        return
    mood = what
    mood_for = 0.
    look.active = what != DEAD
    look.nod = 0.
    in_hand.visible = what in [WARN, CHASE, FIGHT, RUN]
    at_hip.visible = not in_hand.visible
    solid.get_child(0).set_deferred("disabled", what == DEAD)
    if what != FIGHT:
        if gleam:
            gleam.visible = false
        fighter.active = false
        fighter.influence = 0.
        fighter.standing = false
        state = DRILL
        sharp = false
    if what == FIGHT:
        _on_guard()
        fighter.influence = .25
        rest = randf_range(.5, 1.3)

# ------------------------------------------------------------------ what he does

func act(delta: float) -> void:
    since += delta
    mood_for += delta
    bare = armed()
    if unaware():
        look.near = 0. # his head does not turn after somebody he has not noticed
    var light: Vector3 = world.light_at(global_position + Vector3.UP)
    for m in irons:
        m.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))
    var glow: Vector3 = camp.glow_on(global_position + Vector3.UP * .9)
    for m in paints:
        m.set_shader_parameter("fire", glow)
    var to := player.global_position - global_position
    to.y = 0.
    var far := to.length()
    match mood:
        CALM:
            _live(delta)
        WARN:
            _wary(delta, to)
        CHASE:
            _chase(delta, far)
        FIGHT:
            ring = camp.global_position
            ring_wide = 60.
            fighter.influence = move_toward(fighter.influence, 1., delta * 2.6)
            if state == LEAVE or state == DRILL:
                state = READY
            _at_it(delta, far)
        HOME:
            play("walk")
            _go_to(place, WALKS, delta)
            if Vector2(place.x - global_position.x, place.z - global_position.z).length() < .5:
                global_position = Vector3(place.x, global_position.y, place.z)
                feel(CALM)
        RUN:
            # Away from you, and along the shore where there is water in the way.
            play("run")
            var from := global_position - player.global_position
            from.y = 0.
            from = from.normalized()
            for turn_by: float in [0., .5, -.5, 1., -1., 1.5, -1.5, 2., -2.]:
                var that := from.rotated(Vector3.UP, turn_by)
                if [2., 5., 9.].all(func(d: float) -> bool: return not world.wet(global_position.x + that.x * d, global_position.z + that.z * d)):
                    from = that
                    break
            _go_to(global_position + from * 8., RUNS * 1.15, delta)
            clips.speed_scale = clampf(speed_now / RUNS, .6, 1.2)
            # Gone for good once he is far off, and not before your eyes.
            var seen: bool = -camp.head.global_basis.z.dot((global_position - camp.head.global_position).normalized()) > .45
            if away > 45. and not seen or away > 85.:
                mood = AWAY
                died = camp.day.days
                robbed = true
                visible = false
        DEAD:
            _lie(delta)
        AWAY:
            visible = false

## On his feet with the iron in his hand, and he does not take his eyes off you.
func _wary(delta: float, to: Vector3) -> void:
    play("guard")
    if does == "sit" and mood_for < 1.5:
        # Off the log first.
        var off := place + Vector3(sin(place_way), 0, cos(place_way)) * .62 - global_position
        off.y = 0.
        global_position += off * (1. - exp(-delta * 5.))
    _turn(atan2(to.x, to.z), delta, 5.)
    settle()

func _chase(delta: float, far: float) -> void:
    play("run")
    _go_to(player.global_position, RUNS, delta)
    clips.speed_scale = clampf(speed_now / RUNS, .6, 1.15)
    if far < NEAR_ENOUGH:
        clips.speed_scale = 1.
        feel(FIGHT)

func _at_it(delta: float, far: float) -> void:
    _fight(delta, true)
    if far > 5.6 and state == READY:
        feel(CHASE)

func _live(delta: float) -> void:
    if does in ["sit", "search"]:
        play(does)
        look.nod = .62 if camp.has_method("dozes") and camp.dozes(self) else 0.
        global_position = Vector3(place.x, global_position.y, place.z)
        _turn(place_way, delta, 4.)
        return
    # Up and down along the edge of the clearing.
    pause -= delta
    if beat.size() < 2 or pause > 0.:
        play("idle")
        return
    play("walk")
    _go_to(beat[next], WALKS, delta)
    if Vector2(beat[next].x - global_position.x, beat[next].z - global_position.z).length() < .6:
        next = (next + 1) % beat.size()
        pause = randf_range(5., 14.)

func _turn(want: float, delta: float, fast: float) -> void:
    rotation.y = lerp_angle(rotation.y, want, 1. - exp(-delta * fast))

func _go_to(where: Vector3, fast: float, delta: float) -> void:
    var way: Vector3 = camp.way(self, where)
    _turn(atan2(way.x, way.z), delta, 6.)
    speed_now = move_toward(speed_now, fast, delta * 6.)
    global_position += Vector3(sin(rotation.y), 0, cos(rotation.y)) * speed_now * delta
    global_position = camp.clear_of(self, global_position)
    settle()

# ------------------------------------------------------------------ how he fights

## Only whoever's turn it is strikes.
func _choose() -> void:
    if not camp.may(self):
        rest = randf_range(.2, .5)
        return
    super()

## Between two of his cuts there is time to do something.
func struck_him() -> void:
    super()
    rest += .5

func _footwork(delta: float, far: float, way: Vector3) -> Vector3:
    circle_for -= delta
    if circle_for < 0.:
        circle = [-1., 1., 0.].pick_random()
        circle_for = randf_range(1.2, 3.)
    var mine: bool = camp.may(self, false)
    var out := far - (Feel.STAND_OFF if mine else 3.0)
    var walk := Vector3.ZERO
    if out > .14:
        walk = way * minf(out * 2.4, 1.) * Feel.WALK * (1.35 if mine else 1.)
    elif out < -.14:
        walk = -way * minf(-out * 2.4, 1.) * (Feel.GIVES_CLOSE if far < Feel.TOO_CLOSE or not mine else Feel.GIVES)
    return walk + way.cross(Vector3.UP) * circle * Feel.CIRCLE + camp.apart(self) * .9

func _move(walk: Vector3, delta: float) -> void:
    var was := global_position
    super(walk, delta)
    var free: Vector3 = camp.clear_of(self, global_position)
    if free != global_position:
        global_position = Vector3(free.x, global_position.y, free.z)
        travel = (global_position - was) / maxf(delta, .001) * .5

# ------------------------------------------------------------------ what happens to him

func hurt(where: String, way: Vector3, fast: float, edge := 0.) -> void:
    if not alive():
        return
    if unaware() and edge > .5 and where in ["head", "chest", "shoulder"]:
        quietly = true
        _loses(life + 1., way, true)
        return
    # Thrown open, he has nothing to take the worst of it off.
    var hard := clampf(fast / 9., .35, 1.3) * (1.7 if state == REEL and fighter.active else 1.)
    _loses(lerpf(.10, .29, edge) * hard * {"head": 1.6, "leg": .6, "arm": .6}.get(where, 1.), way, edge > .5)
    if mood != DEAD and fighter.active:
        super(where, way, fast)

## An arrow.
func shot(where: String, way: Vector3, fast: float) -> void:
    if not alive():
        return
    var hard := clampf((fast - 8.) / 28., .12, 1.15)
    if unaware() and hard > .4 and where in ["head", "chest"]:
        quietly = true
        _loses(life + 1., way, true)
        return
    _loses({"head": 1.3, "chest": .92, "shoulder": .45, "leg": .30, "arm": .24}.get(where, .4) * hard, way, true)
    if mood != DEAD and fighter.active:
        super.hurt(where, way, 5. + 4. * hard)

func _loses(much: float, way: Vector3, bleeds: bool) -> void:
    life -= much
    if bleeds:
        camp.blood.drop(global_position + Vector3(way.x, 0, way.z) * randf_range(.1, .5), clampf(much * 2., .2, .9))
    if life <= 0.:
        _dies(way)
        return
    worn = clampf(1. - life / style.get("life", 1.), 0., 1.) * .9
    if mood == RUN:
        return
    camp.alarm(self)
    if life < GIVES_UP and camp.living().size() == 1 and mood in [CHASE, FIGHT] and not has_meta("stays") and not has_key():
        # The last of them, and in a bad way. Most run.
        if randf() < .65:
            feel(RUN)
        else:
            set_meta("stays", true)

func _dies(way: Vector3) -> void:
    fell_way = 1. if Vector3(way.x, 0, way.z).dot(global_basis.z) > 0. else -1.
    var at: Transform3D = (in_hand if in_hand.visible else at_hip).get_child(0).global_transform
    var had := in_hand.visible
    feel(DEAD)
    in_hand.visible = false
    at_hip.visible = false
    camp.dropped(at, travel + Vector3.UP * .5 if had else Vector3.ZERO)
    fell = 0.
    died = camp.day.days
    clips.speed_scale = 1.
    clips.play("fall_back" if fell_way < 0. else "fall_front", .12)
    camp.gone(self)

func _lie(delta: float) -> void:
    var was := fell
    fell += delta
    if was < .95 and fell >= .95:
        camp.noise.play("thump", global_position + Vector3.UP * .2, 1., .7)
    if was < 2.2 and fell >= 2.2:
        camp.blood.drop(global_position + global_basis.z * .95 * fell_way, 1.)
    lie(fell_way, delta)

## Another day, another man.
func again() -> void:
    life = style.get("life", 1.)
    worn = 0.
    quietly = false
    remove_meta("stays")
    robbed = false
    # Whoever takes his place has another, as long as there is a use for it.
    if key and camp.coffer and camp.coffer.lock.shut and not camp.things.has(&"key"):
        key.visible = true
    visible = true
    mood = HOME
    get_child(0).basis = Basis.IDENTITY
    for a in skeleton.get_children():
        if String(a.name).begins_with("Arrows_"):
            a.queue_free()
    feel(CALM)
    global_position = place
    rotation.y = place_way
    settled = false
