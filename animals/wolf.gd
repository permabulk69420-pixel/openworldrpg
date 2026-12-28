extends Node3D
## The wolf in the wood by the lake. He goes his round, and howls at night. When somebody comes into his wood he follows, keeps
## behind him and comes nearer, growls, crouches and leaps. Step aside, or meet him with a blade. Hurt badly enough he runs,
## and leaves a trail. He does not like fire. raid.gd sends him to the hens at night.

enum {ROAM, REST, HOWL, STALK, CROUCH, LEAP, LAND, BITE, BACK, HURT, FLEE, DOWN, COME, DIG, SLINK}
const NEAR := [10., 34.] # where each body hands over to a plainer one
const GONE := 120.
const WALK := 1.0 # metres a second of the gaits as they were made
const TROT := 2.6
const RUN := 6.5
const SNEAK := .55
const LEASH := 105. # how far from home he goes after somebody
const HIGH := 1.7 # metres that his shadow's picture is wide and high
const HEART := Vector3(0, .59, .13)
const VITAL := .125
const LEAPS := .60 # seconds in the air
const SHUTS := .345 # and until his teeth meet, when he only snaps
const Life := preload("res://player/life.gd")
const DAYS := 1 # how long until there is another
const GIVES := [[&"pelt", 2.2]]
# What there is of him to hit: from which bone and where from it, to which, how thick, and what an arrow there costs him of
# his life in a minute.
const PARTS := [["head", "Head", Vector3(0, .035, .02), "Head", Vector3(0, .015, .27), .080, 4.], ["neck", "NeckA", Vector3(0, -.02, 0), "Head", Vector3.ZERO, .105, 4.],
    ["chest", "Chest", Vector3(0, -.10, .10), "Ribs", Vector3(0, -.10, 0), .160, 1.8], ["belly", "Ribs", Vector3(0, -.09, 0), "Hips", Vector3(0, -.05, .02), .130, 1.3],
    ["leg", "BladeL", Vector3.ZERO, "ElbowL", Vector3.ZERO, .065, .5], ["leg", "BladeR", Vector3.ZERO, "ElbowR", Vector3.ZERO, .065, .5],
    ["leg", "ElbowL", Vector3.ZERO, "PawL", Vector3.ZERO, .034, .35], ["leg", "ElbowR", Vector3.ZERO, "PawR", Vector3.ZERO, .034, .35],
    ["leg", "ThighL", Vector3.ZERO, "ShinL", Vector3.ZERO, .080, .7], ["leg", "ThighR", Vector3.ZERO, "ShinR", Vector3.ZERO, .080, .7],
    ["leg", "ShinL", Vector3.ZERO, "FootL", Vector3.ZERO, .034, .35], ["leg", "ShinR", Vector3.ZERO, "FootR", Vector3.ZERO, .034, .35]]

var herd: Node3D # wild.gd
var world: Node3D
var player: Node3D
var home: Vector2
var den := Vector2.INF # where he belongs, while a raid has him elsewhere
var raids := false
var fed := false # and has had what he came for
var trail: PackedVector2Array # the way there
var leg := 0
var hurries := false
var size := 1. # as the deer have it
var state := ROAM
var since := 0. # seconds in it
var left := 0. # until he does something else
var way := 0.
var goal := Vector2.ZERO
var speed := 0.
var away := INF
var ring := 14. # how near he means to come
var nerve := 5. # seconds until he dares
var side := 1. # which way round he goes
var sulk := 0. # seconds in which he will have nothing to do with you
var landed := false # this leap has met something
var aim := Vector3.ZERO
var rush := 0. # how fast he leaps
var hop := 0. # how high he is above
var ground := 0.
var travel := Vector3.ZERO # for blades
var settled := false
var lean := 0.
var clips: AnimationPlayer
var gaze: Node3D
var coat: ShaderMaterial
var fur: ShaderMaterial
var shadow: MeshInstance3D
var next_light := 0.
var next_look := 0.
var skeleton: Skeleton3D
var solid: AnimatableBody3D
var life := 1.
var loss := 0.
var doom := -1.
var bled := 0.
var fell := 0.
var died := 0
var cut := 0.
var taken := 0
var throat := AudioStreamPlayer3D.new()
var far_off := AudioStreamPlayer3D.new() # the howl
var sounds := {}
var howls := 40.
var said := 0.

func setup() -> void:
    var body: Node3D = preload("wolf.glb").instantiate()
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    for clip: String in ["idle", "walk", "trot", "run", "stalk", "growl", "eat"]:
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    skeleton = body.find_children("*", "Skeleton3D", true, false)[0]
    coat = ShaderMaterial.new()
    coat.shader = preload("wolf.gdshader")
    coat.set_shader_parameter("albedo", preload("wolf_albedo.jpg"))
    coat.set_shader_parameter("flesh", preload("flesh.jpg"))
    fur = ShaderMaterial.new()
    fur.shader = preload("fur.gdshader")
    fur.set_shader_parameter("locks", preload("wolf_fur.png"))
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        var level := String(mesh.name).right(1).to_int()
        mesh.material_override = fur if "Fur" in mesh.name else coat
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_begin = 0. if level == 0 else NEAR[level - 1]
        mesh.visibility_range_end = GONE if level == 2 else NEAR[level]
    gaze = preload("stag.gd").Gaze.new()
    gaze.target = player
    gaze.parts = {"NeckA": .34, "NeckB": .30, "Head": .36}
    skeleton.add_child(gaze)
    shadow = MeshInstance3D.new()
    var lie := PlaneMesh.new()
    lie.size = Vector2.ONE
    lie.subdivide_depth = 2
    shadow.mesh = lie
    var dark := ShaderMaterial.new()
    dark.shader = preload("res://people/shadow.gdshader")
    dark.set_shader_parameter("shape", preload("wolf_shadow.png"))
    shadow.material_override = dark
    shadow.top_level = true
    shadow.visibility_range_end = 50.
    add_child(shadow)
    solid = AnimatableBody3D.new()
    solid.set_meta("beast", self)
    for part: Array in [[.17, .95, Vector3(0, .60, -.05), PI / 2.], [.12, .42, Vector3(0, .80, .46), PI / 2.]]:
        var shape := CollisionShape3D.new()
        var round_ := CapsuleShape3D.new()
        round_.radius = part[0]
        round_.height = part[1]
        shape.shape = round_
        shape.position = part[2]
        shape.rotation.x = part[3]
        solid.add_child(shape)
    var lies := CollisionShape3D.new()
    var long := CapsuleShape3D.new()
    long.radius = .13
    long.height = .95
    lies.shape = long
    lies.rotation.x = PI / 2.
    lies.position = Vector3(-.28, .13, 0)
    lies.disabled = true
    solid.add_child(lies)
    add_child(solid)
    for kind: Array in [["growl", 3], ["snarl", 3], ["snap", 3], ["yelp", 2], ["howl", 3]]:
        sounds[kind[0]] = range(kind[1]).map(func(i: int): return load("res://animals/sound/wolf_%s_%d.wav" % [kind[0], i]))
    throat.unit_size = 5.
    throat.max_distance = 70.
    throat.position = Vector3(0, .9, .6)
    add_child(throat)
    far_off.unit_size = 34.
    far_off.max_distance = 700.
    far_off.attenuation_filter_cutoff_hz = 20500.
    far_off.position = Vector3(0, 1., .5)
    add_child(far_off)
    way = randf() * TAU
    howls = randf_range(20., 90.)
    _go(ROAM)

func _say(what: String, loud := 0., pitch := 1.) -> void:
    var from := far_off if what == "howl" else throat
    from.stream = sounds[what].pick_random()
    from.volume_db = loud
    from.pitch_scale = pitch * randf_range(.95, 1.05)
    from.play()

func _play(clip: String, rate := 1., blend := .25) -> void:
    if clips.current_animation != clip:
        clips.play(clip, blend)
    clips.speed_scale = rate

func _once(clip: String, blend := .12) -> void:
    clips.stop(true)
    clips.play(clip, blend)
    clips.speed_scale = 1.

func _at() -> Vector2:
    return Vector2(global_position.x, global_position.z)

func _you() -> Vector2:
    return Vector2(player.global_position.x, player.global_position.z)

## Off to where the hens are, along this way.
func raid(along: PackedVector2Array) -> void:
    if den == Vector2.INF:
        den = home
    trail = along
    leg = 1
    home = along[-1]
    raids = true
    fed = false
    life = 1.
    loss = 0.
    doom = -1.
    sulk = 0.
    global_position = Vector3(along[0].x, global_position.y, along[0].y)
    rotation.y = atan2(along[1].x - along[0].x, along[1].y - along[0].y)
    settled = false
    _go(COME)

## After you, or on his way to be?
func astir() -> bool:
    return away < 70. and (raids or loss > 0. and state != DOWN or state in [STALK, CROUCH, LEAP, LAND, BITE, BACK, HURT])

func _go(what: int) -> void:
    if what == ROAM and raids:
        raids = false
        home = den
    elif raids and what in [SLINK, FLEE]:
        # Back the way he came, from wherever on it he is nearest to.
        hurries = what == FLEE
        what = SLINK
        leg = 0
        for i in trail.size():
            if trail[i].distance_to(_at()) < trail[leg].distance_to(_at()):
                leg = i
    state = what
    since = 0.
    match what:
        ROAM:
            left = 40.
            goal = home
            # Once he has got wind of somebody his round takes him that way. By day the road is far enough off, by night it is not.
            var scent := sulk <= 0. and life > .5 and _you().distance_to(home) < (100. if _night() else 55.) and randf() < .65
            for n in 12:
                var a := randf() * TAU
                var p := home + Vector2(cos(a), sin(a)) * (70. if _night() else 42.) * sqrt(randf())
                if scent:
                    p = _you() + Vector2(cos(a), sin(a)) * randf_range(9., 18.)
                if herd.open_at(p) and p.distance_to(_at()) > 8.:
                    goal = p
                    break
        REST:
            left = randf_range(4., 14.)
        STALK:
            pass
        CROUCH:
            _once("crouch")
            _say("snarl", 2.)
            speed = 0.
        LEAP:
            _once("leap", .05)
            landed = false
            var to := aim - global_position
            to.y = 0.
            way = atan2(to.x, to.z)
            rotation.y = way
            rush = clampf((to.length() - .35) / (LEAPS * .8), 3.2, 7.2)
        LAND:
            _once("land", .08)
        BITE:
            _once("bite")
            _say("snarl", 1., 1.15)
            landed = false
        BACK:
            left = randf_range(1.5, 2.6)
            side = [-1., 1.].pick_random()
            var from := _at() - _you()
            way = atan2(from.x, from.y) + side * randf_range(.3, 1.1)
        HURT:
            _once("hurt", .06)
            _say("yelp", 2.)
        FLEE:
            left = randf_range(9., 13.)
            var from := _at() - _you()
            way = atan2(from.x, from.y) + randf_range(-.4, .4)
        DIG:
            left = 15.

func _night() -> bool:
    return herd.day.hour > 20.5 or herd.day.hour < 5.5

## Is there anything he can still do?
func alive() -> bool:
    return state != DOWN

## Bones as they stand now, and how a point goes with them.
func _bone(name_: String, off := Vector3.ZERO) -> Vector3:
    return skeleton.global_transform * (skeleton.get_bone_global_pose(skeleton.find_bone(name_)) * off)

func body() -> Array:
    return PARTS.map(func(p: Array) -> Array: return [p[0], _bone(p[1], p[2]), _bone(p[3], p[4]), p[5], p[1], p[6]])

# ------------------------------------------------------------------ what happens to him

func shot(part: Array, where: Vector3, went: Vector3, fast: float) -> bool:
    if state == DOWN:
        return false
    var chest := skeleton.find_bone("Chest")
    var heart: Vector3 = skeleton.global_transform * (skeleton.get_bone_global_pose(chest) * (skeleton.get_bone_global_rest(chest).affine_inverse() * HEART))
    var by := Geometry3D.get_closest_point_to_segment(heart, where, where + went * .36).distance_to(heart)
    var hard := clampf((fast - 9.) / 16., .15, 1.)
    herd.blood.drop(where, .5)
    bled = 0.
    var ends := false
    if part[0] == "head" and fast > 14.:
        doom = 0.
        ends = true
    elif by < VITAL and fast > 17. or part[0] == "neck" and fast > 22.:
        doom = randf_range(.8, 1.8)
        ends = true
    loss += part[5] / 60. * hard
    life -= .12 * hard
    _say("yelp", 3.)
    if state != LEAP:
        _go(FLEE)
    return ends

## A blade, or a stick, has landed on him.
func hurt(where: String, way_: Vector3, fast: float, edge := 0.) -> void:
    if state == DOWN:
        return
    var hard := clampf(fast / 9., .35, 1.3)
    var much := lerpf(.13, .42, edge) * hard * (1.6 if where == "head" else (.6 if where == "leg" else 1.))
    life -= much
    landed = true
    if edge > .5:
        loss += much / 60.
        herd.blood.drop(global_position + Vector3.UP * .4, .6)
    travel += Vector3(way_.x, 0, way_.z) * 2.2 * hard
    if life <= 0.:
        _drop()
    else:
        _go(HURT)

## Something hard was in his way, though nobody swung it: he has nothing between his teeth.
func spoil(fast: float) -> void:
    if state in [LEAP, BITE] and not landed:
        landed = true
        life -= .03 * clampf(fast / 5., 0., 1.4)
        travel *= .35
        _go(HURT)

func biting() -> bool:
    return state in [LEAP, BITE] and not landed

func startle(_in := 0.) -> void:
    if state in [COME, DIG]:
        _go(SLINK)
    if state in [ROAM, REST, HOWL]:
        side = [-1., 1.].pick_random()
        if away > 45.:
            _go(FLEE)
            left = 3.
        else:
            _notice()

func forget() -> void:
    if state != DOWN:
        global_position = Vector3(home.x, global_position.y, home.y)
        settled = false
        sulk = 60.
        _go(ROAM)

func _drop() -> void:
    state = DOWN
    fell = 0.
    life = 0.
    speed = 0.
    hop = 0.
    died = herd.day.days
    gaze.active = false
    clips.speed_scale = 1.
    clips.stop(true)
    clips.play("die", .12)
    _say("yelp", 1., .8)
    for i in 3:
        (solid.get_child(i) as CollisionShape3D).set_deferred("disabled", i < 2)

## Another has come into the wood.
func _again() -> void:
    life = 1.
    loss = 0.
    doom = -1.
    cut = 0.
    taken = 0
    sulk = 0.
    skinned(0.)
    gaze.active = true
    get_child(0).basis = Basis.IDENTITY
    for i in 3:
        (solid.get_child(i) as CollisionShape3D).set_deferred("disabled", i == 2)
    for a in skeleton.get_children():
        if a is BoneAttachment3D:
            a.queue_free()
    settled = false
    global_position = Vector3(home.x, 0, home.y)
    _go(ROAM)
    clips.play("walk")

func skinned(much: float) -> void:
    coat.set_shader_parameter("skinned", much)
    for mesh: MeshInstance3D in get_child(0).find_children("Fur*", "MeshInstance3D", true, false):
        mesh.visible = much < .12

func spent(_much: float) -> void:
    pass

func _lie(delta: float, y: float) -> void:
    var was := fell
    fell += delta
    if was < .75 and fell >= .75:
        herd.noise.play("thump", global_position + Vector3.UP * .2, .9, .7)
        herd.blood.drop(global_position - global_basis.x * .25, .8)
    global_position.y = lerpf(global_position.y, y, 1. - exp(-delta * 14.))
    var up := _slope(.4)
    var to := Quaternion(Vector3.UP, global_basis.inverse() * up)
    var b: Node3D = get_child(0)
    b.basis = Basis(b.basis.get_rotation_quaternion().slerp(to, 1. - exp(-delta * 7.)))
    solid.basis = Basis(to)
    var x := global_basis.x
    shadow.global_transform = Transform3D(Basis(x * .95, up, global_basis.z * 1.5), global_position - x * .24 + up * .03)

func _slope(far: float) -> Vector3:
    var y := global_position.y
    var over := func(d: Vector3) -> float:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return h if not is_nan(h) else y
    var x := global_basis.x
    var z := global_basis.z
    return (z + Vector3.UP * (over.call(z * far) - over.call(-z * far)) / (2. * far)).cross(x + Vector3.UP * (over.call(x * far) - over.call(-x * far)) / (2. * far)).normalized()

func _bleed(delta: float) -> void:
    if loss <= 0. and doom < 0.:
        life = minf(1., life + delta / 600.)
        return
    life -= loss * delta
    if doom >= 0.:
        doom -= delta
        if doom <= 0.:
            life = 0.
    if life <= 0. and state != LEAP:
        _drop()
        return
    bled += speed * delta + delta * .22
    if bled > lerpf(1.4, 3.2, clampf(away / 90., 0., 1.)):
        bled = 0.
        herd.blood.drop(global_position - global_basis.z * randf_range(-.2, .4) + global_basis.x * randf_range(-.1, .1), clampf(loss * 24. + randf_range(-.2, .2), .12, .8))

# ------------------------------------------------------------------ what goes on in him

func _process(delta: float) -> void:
    delta = clampf(delta, .001, .05)
    away = global_position.distance_to(player.global_position)
    sulk = maxf(0., sulk - delta)
    _howl(delta)
    var y: float = world.height_at(global_position.x, global_position.z) if away < GONE else NAN
    if is_nan(y):
        visible = false
        clips.active = false
        settled = false
        if state == DOWN and herd.day.days >= died + DAYS:
            _again()
        elif state != DOWN and state != ROAM:
            _go(ROAM)
        return
    if not settled:
        settled = true
        visible = true
        clips.active = true
        global_position.y = y
        ground = y
        if state == DOWN:
            clips.play("die")
            clips.seek(9., true)
    if state == DOWN:
        _lie(delta, y)
    else:
        since += delta
        _mind(delta)
        if state != DOWN:
            _move(delta, y)
            _bleed(delta)
    preload("res://people/pace.gd").keep(clips, away, delta)
    next_light -= delta
    if next_light < 0.:
        next_light = .2
        var light: Vector3 = world.light_at(global_position + Vector3.UP * .7)
        var shade := Vector3(light.x, maxf(light.y, .32), light.z)
        coat.set_shader_parameter("shade", shade)
        var moon: float = herd.day.dark * herd.day.clear * .55
        coat.set_shader_parameter("glint", moon)
        fur.set_shader_parameter("glint", moon)
        fur.set_shader_parameter("shade", shade)
        (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)

## One hears him from the town, on a still night.
func _howl(delta: float) -> void:
    howls -= delta
    if howls > 0. or state not in [ROAM, REST] or away < 30.:
        return
    howls = randf_range(60., 170.) if _night() else randf_range(400., 900.)
    if not _night() and randf() < .6:
        return
    if settled:
        _go(HOWL)
        _once("howl", .4)
    _say("howl", 0.)

func _notice() -> void:
    ring = clampf(away, 9., 16.)
    nerve = randf_range(5., 8.)
    side = [-1., 1.].pick_random()
    _go(STALK)

func _burns() -> bool:
    return herd.things.held(0, &"torch") != null or herd.things.held(1, &"torch") != null

## Does he see or hear you? Less if you are down low and keep still.
func _finds_you() -> bool:
    var p: Node3D = herd.life.player
    var far: float = (5. if p.is_low() or p.sits > .2 else 6.7) + herd.rush * 14.
    var to := (player.global_position - global_position).normalized()
    if global_basis.z.dot(to) < -.2:
        far *= .7
    return away < far

func _mind(delta: float) -> void:
    left -= delta
    said -= delta
    var hidden: bool = herd.life.down
    match state:
        ROAM, REST, HOWL:
            if hidden or since < .3:
                pass
            elif sulk > 0. or life < .4:
                if away < 24.:
                    _go(FLEE)
                    return
            elif away < (30. if _night() else 20.) + herd.rush * 10.:
                _notice()
                return
            if state == HOWL and since > 5.2 or state != HOWL and left < 0.:
                _go(ROAM if state != ROAM else REST)
            elif state == ROAM and _at().distance_to(goal) < 1.2:
                _go(REST)
        STALK:
            if hidden or away > 48. or _at().distance_to(home) > LEASH:
                sulk = maxf(sulk, 20.)
                _go(ROAM)
                return
            var fire := _burns()
            var looked := (-player.global_basis.z).dot((global_position + Vector3.UP * .6 - player.global_position).normalized()) > .86
            ring = move_toward(ring, 6.4 if fire else 4.6, delta * (.55 if looked else 1.3))
            if away < 9.5:
                nerve -= delta * (.3 if fire else (.8 if looked else 1.4))
                if said <= 0.:
                    said = randf_range(2.2, 4.5)
                    _say("growl", 0.)
            if away < 1.5 and since > .4 and _clear_to_you():
                _go(BITE)
            elif nerve <= 0. and away < 4.9 and away > 2. and _clear_to_you():
                _go(CROUCH)
        CROUCH:
            _face(delta, 7.)
            if since > .55:
                aim = player.global_position + herd.going * .30
                if away > 5.6:
                    nerve = .6
                    _go(STALK)
                else:
                    _go(LEAP)
        LEAP:
            if not landed and since > .14:
                var teeth := _bone("Head", Vector3(0, -.02, .27))
                if _off_you(teeth) < .16:
                    landed = true
                    _say("snap", 3.)
                    herd.life.hit(Life.BODY, teeth)
            if since > LEAPS:
                if not landed:
                    _say("snap", 0.)
                _go(LAND)
        LAND:
            if since > .42:
                _go(BITE if away < 1.4 and randf() < .5 and not landed else BACK)
        BITE:
            if since < .30:
                _face(delta, 6.)
            if since >= SHUTS and since - delta < SHUTS:
                _say("snap", 1.)
                if not landed and _off_you(_bone("Head", Vector3(0, -.02, .24))) < .34:
                    herd.life.hit(Life.BODY, global_position)
                landed = true
            if since > .78:
                _go(BACK)
        BACK:
            if left < 0. or away > 9.:
                ring = 7.5
                nerve = randf_range(1.4, 4.2)
                _go(STALK)
        HURT:
            if since > .55:
                _go(FLEE if life < .38 else BACK)
        FLEE:
            if left < 0. or away > 60.:
                sulk = 100.
                _go(ROAM)
        COME, DIG:
            if hidden or _burns() and away < 40.:
                _go(SLINK)
            elif _finds_you():
                if away < 11.:
                    _notice()
                else:
                    _go(SLINK)
            elif state == DIG:
                if left < 0.:
                    fed = true
                    _go(SLINK)
            elif _at().distance_to(trail[leg]) < (1.4 if leg < trail.size() - 1 else .45):
                if leg == trail.size() - 1:
                    _go(DIG)
                else:
                    leg += 1
        SLINK:
            if _at().distance_to(trail[leg]) < 1.8:
                leg -= 1
            if leg < 0 or away > 80.:
                leg = maxi(leg, 0)
                sulk = 100. if hurries else 20.
                _go(ROAM)

func _face(delta: float, fast: float) -> void:
    var to := _you() - _at()
    way = atan2(to.x, to.y)
    rotation.y += clampf(angle_difference(rotation.y, way), -fast * delta, fast * delta)

## How far a point is from the outside of you.
func _off_you(p: Vector3) -> float:
    var eyes := player.global_position
    return Geometry3D.get_closest_point_to_segment(p, eyes, eyes + Vector3.DOWN * 1.35).distance_to(p) - .19

func _clear_to_you() -> bool:
    return _free(_you() - _at(), away - .5)

## Is there room that way? Trunks, walls and water are not.
func _free(to: Vector2, far: float) -> bool:
    var d := Vector3(to.x, 0, to.y).normalized()
    var from := global_position + Vector3.UP * .55
    var end := global_position + d * far
    var y: float = world.height_at(end.x, end.z)
    if is_nan(y) or absf(y - global_position.y) > far * .95 + .3 or world.wet(end.x, end.z):
        return false
    var ray := PhysicsRayQueryParameters3D.create(from, Vector3(end.x, y + .55, end.z), 1)
    ray.exclude = [solid.get_rid()]
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    return hit.is_empty() or hit.collider is CharacterBody3D or hit.normal.y > .6

## The way that is open, as near as can be to the one he would like.
func _clear(want: float, far: float) -> float:
    for n in 11:
        var a := want + ceilf(n / 2.) * .33 * (side if n % 2 else -side)
        if _free(Vector2(sin(a), cos(a)), far):
            return a
    return want + PI

func _move(delta: float, y: float) -> void:
    var want := 0.
    var turn := 2.2
    var heading := rotation.y
    match state:
        ROAM:
            var to := goal - _at()
            heading = atan2(to.x, to.y)
            want = TROT if sulk > 0. or _at().distance_to(home) > 80. else WALK
        STALK:
            # Round you, to where you are not looking, on a circle that gets smaller.
            var from := _at() - _you()
            var now := atan2(from.x, from.y)
            var look := player.global_basis.z
            var behind := angle_difference(now, atan2(look.x, look.z))
            if absf(behind) > .5:
                side = signf(behind)
            var a := now + clampf(absf(behind), .25, .8) * side
            var to := _you() + Vector2(sin(a), cos(a)) * ring - _at()
            heading = atan2(to.x, to.y)
            want = 0. if to.length() < .4 else (4.6 if away > 18. else (TROT if away > 9. or absf(behind) > .9 else WALK))
            if nerve < 1. and away > ring - .5:
                # Now he comes straight.
                heading = atan2(-from.x, -from.y)
                want = 3.6 if away > 6. else WALK
            turn = 3.4
        COME:
            var to := trail[leg] - _at()
            var last := _at().distance_to(trail[-1])
            heading = atan2(to.x, to.y)
            want = TROT if last > 26. else (WALK if last > 11. else SNEAK * 1.35)
        DIG:
            heading = atan2(herd.HENS.x - _at().x, herd.HENS.y - _at().y)
            turn = 2.6
        SLINK:
            var to := trail[leg] - _at()
            heading = atan2(to.x, to.y)
            want = RUN * clampf(life * 1.3 + .25, .5, 1.) if hurries else 4.2
            turn = 5.
        LEAP:
            want = rush
            heading = way
        LAND:
            want = 1.2
        BACK:
            heading = way
            want = 5.2
            turn = 5.5
        FLEE:
            heading = way
            want = RUN * clampf(life * 1.3 + .25, .5, 1.)
            turn = 4.5
    if state in [ROAM, STALK, BACK, FLEE, COME, DIG, SLINK]:
        next_look -= delta
        if next_look < 0.:
            next_look = .09
            # Along his own way to the hens there is nothing to go round.
            way = heading if state in [COME, DIG] else _clear(heading, 1.6 if want < 3. else 3.2)
            if state in [BACK, FLEE, SLINK]:
                next_look = .06
        var off := angle_difference(rotation.y, way)
        rotation.y += clampf(off, -turn * delta, turn * delta)
        speed = move_toward(speed, want * clampf(1.25 - absf(off) * .55, .2, 1.), delta * (9. if want > 3. else 4.))
    elif state == LEAP:
        speed = rush
    else:
        speed = move_toward(speed, want, delta * 14.)
    var go := Vector3(sin(rotation.y), 0, cos(rotation.y))
    travel = travel.lerp(go * speed, 1. - exp(-delta * (30. if state == LEAP else 6.)))
    var step := travel * delta
    if step.length() > .0005:
        if state == LEAP and _off_you(global_position + Vector3.UP * .8 + step) < .18:
            step *= .25 # he is up against you
        if _free(Vector2(step.x, step.z), .55) or state in [ROAM, BACK, FLEE] and speed < 1.:
            global_position += step
        elif state == LEAP:
            landed = true
            speed = 0.
            rush = 0.
        else:
            speed = 0.
            side = -side
    hop = .50 * sin(PI * pow(minf(since / LEAPS, 1.), 1.35)) if state == LEAP else move_toward(hop, 0., delta * 3.)
    ground = lerpf(ground, y, 1. - exp(-delta * 14.))
    global_position.y = ground + hop
    var front: float = world.height_at(global_position.x + go.x * .4, global_position.z + go.z * .4)
    var back: float = world.height_at(global_position.x - go.x * .4, global_position.z - go.z * .4)
    if not is_nan(front) and not is_nan(back):
        lean = lerpf(lean, clampf(atan2(back - front, .8), -.5, .5), 1. - exp(-delta * 7.))
    get_child(0).rotation.x = lean
    solid.collision_layer = 0 if state in [LEAP, LAND] else 1
    if state in [ROAM, REST, STALK, BACK, FLEE, COME, DIG, SLINK]:
        if speed > 4.3:
            _play("run", clampf(speed / RUN, .72, 1.2))
        elif speed > 1.55:
            _play("trot", clampf(speed / TROT, .7, 1.5))
        elif speed > .10:
            if state == STALK and away < 14. or state == COME and speed < .85:
                _play("stalk", clampf(speed / SNEAK, .6, 2.))
            else:
                _play("walk", clampf(speed / WALK, .5, 1.6))
        elif state == STALK:
            _play("growl", 1., .35)
        elif state == DIG:
            _play("eat" if fmod(since, 7.) < 5.2 else "idle", 1.4, .3)
        else:
            _play("eat" if state == REST and int(home.x + left * 0. + died) % 2 == 1 else "idle")
    gaze.near = 1. if state in [STALK, CROUCH, BITE] or state == REST and away < 40. else 0.
    if away < 50.:
        _shade(go, y)

func _shade(go: Vector3, y: float) -> void:
    var out := Vector3(-world.sun_way.x, 0, -world.sun_way.z)
    var long: float = out.length() / world.sun_way.y
    out = out.normalized()
    var across := go.cross(Vector3.UP)
    var line := (go + across * (.28 if across.dot(out) > 0. else -.28)).normalized()
    var slope := func(d: Vector3) -> Vector3:
        var h: float = world.height_at(global_position.x + d.x, global_position.z + d.z)
        return Vector3(d.x, h - y if not is_nan(h) else 0., d.z)
    var x: Vector3 = -slope.call(line) * HIGH
    var z: Vector3 = -slope.call(out) * HIGH * long
    shadow.global_transform = Transform3D(Basis(x, Vector3.UP, z), Vector3(global_position.x, y + .035, global_position.z) - z * .455 + out * hop * long)
