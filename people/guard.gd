extends "res://people/bandit.gd"
## A guard. They walk their rounds day and night, keeping to the right of the street, and carry a torch when it is dark.
## The round goes on when the player is too far off to see it. One without a way to go stands where he is.
## When somebody has been hit he comes for whoever did it, and law.gd says what then. If it comes to a fight he puts down the
## spear and draws his sword, and fights as the men in the camp do. He does not die of it either.

enum {COMES = 20, STOPS, RISES}
const Torch := preload("res://things/torch.gd")
const Things := preload("res://things/things.gd")
const SPEED := 1.05 # what the clip walks at
const HURRY := 3.3
const REACHES := 2.05 # so near he stops and talks
const DUSK := Vector2(6., 20.2) # between these he needs no light
const LIES := 32. # seconds on the ground
const WAY := {"wind": 1., "chains": [.40, .40, .20], "heavy": .14, "feint": .12, "parries": .66, "riposte": .45, "rest": [.9, 1.9], "poise": .40, "heft": 2., "spent": 1.1, "life": 1.5}

var way: PackedVector3Array # the points of the round; y is how long he stands there
var post_way := 0. # and one without looks this way
var stick: Node3D
var down_spear: MeshInstance3D # while it lies on the ground
var spear_from: Transform3D
var spear_to: Transform3D
var spear_for := 0.

func _init() -> void:
    iron_kind = &"arming"
    next = 1
    pause = 0.

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    style = WAY
    life = WAY.life
    place = position
    post_way = rotation.y
    at_hip.visible = false

func unaware() -> bool:
    return false

func alive() -> bool:
    return mood not in [DEAD, AWAY, RISES]

## Is he only walking his round?
func calm() -> bool:
    return mood == CALM or mood == HOME

func _process(delta: float) -> void:
    if way.is_empty():
        way = get_meta("way", PackedVector3Array())
    super(delta)
    if spear_for > 0. and down_spear:
        spear_for = maxf(0., spear_for - delta)
        var e := pow(1. - spear_for / .6, 2.)
        down_spear.global_transform = Transform3D(Basis(spear_from.basis.get_rotation_quaternion().slerp(spear_to.basis.get_rotation_quaternion(), e)), spear_from.origin.lerp(spear_to.origin, e))
    if away >= GONE:
        if mood != CALM:
            _as_before()
        if way:
            _round(delta)
        return
    if mood == STOPS:
        var to := player.global_position - global_position
        _turn(atan2(to.x, to.z), delta, 6.)
    if not calm():
        return
    var dark: bool = world.hour > DUSK.y or world.hour < DUSK.x
    if dark != (stick != null) and unseen():
        if dark:
            _light()
        else:
            _douse()

func act(delta: float) -> void:
    if camp == null:
        return
    var after := "_torch" if stick else ""
    match mood:
        COMES:
            since += delta
            mood_for += delta
            bare = false
            var to := player.global_position - global_position
            to.y = 0.
            if to.length() < REACHES:
                play("idle" + after)
                camp.stops(self)
                return
            play("run_spear")
            _go_to(player.global_position, HURRY, delta)
            clips.speed_scale = clampf(speed_now / RUNS, .6, 1.15)
        STOPS:
            bare = false
            clips.speed_scale = 1.
            play("idle" + after)
        RISES:
            mood_for += delta
            unlie(delta)
            if mood_for > clips.get_animation("fall_back" if fell_way < 0. else "fall_front").length / .75:
                life = WAY.life
                worn = 0.
                mood = CALM
                solid.get_child(0).set_deferred("disabled", false)
                clips.speed_scale = 1.
                feel(HOME)
        _:
            super(delta)
            if mood == DEAD and fell > LIES and away > 9.:
                clips.play("fall_back" if fell_way < 0. else "fall_front", .1, -.75, true)
                mood = RISES
                mood_for = 0.

func feel(what: int) -> void:
    if mood == what or mood == DEAD or mood == RISES:
        return
    speed_now = minf(speed_now, 1.)
    clips.speed_scale = 1.
    learn()
    if what == HOME:
        # On with the round from wherever that is nearest.
        if way:
            var best := 0
            for i in way.size():
                if Vector2(way[i].x - global_position.x, way[i].z - global_position.z).length() < Vector2(way[best].x - global_position.x, way[best].z - global_position.z).length():
                    best = i
            next = best
            place = Vector3(way[best].x, 0, way[best].z)
    super(what)
    at_hip.visible = false
    var drawn := what in [CHASE, FIGHT, DEAD]
    if drawn and stick:
        _douse()
    if pieces.has("hilt"):
        (pieces.hilt as Node3D).visible = not drawn
        if drawn and not down_spear:
            _lays_down()
        elif not drawn and down_spear:
            down_spear.queue_free()
            down_spear = null
        (pieces.spear as Node3D).visible = not down_spear

## The spear falls beside him and stays there until he has done.
func _lays_down() -> void:
    var spear: MeshInstance3D = pieces.spear
    down_spear = MeshInstance3D.new()
    down_spear.mesh = spear.mesh
    for i in spear.mesh.get_surface_count():
        down_spear.set_surface_override_material(i, spear.get_surface_override_material(i))
    down_spear.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    down_spear.top_level = true
    add_child(down_spear)
    var b := skeleton.find_bone("hand_r")
    spear_from = (skeleton.global_transform * skeleton.get_bone_global_pose(b) * skeleton.get_bone_global_rest(b).affine_inverse()).orthonormalized()
    # It is made standing upright, as he holds it. Its ends say which way it points.
    var box := spear.mesh.get_aabb()
    var low := box.position + box.size * Vector3(.5, 0., .5)
    var high := low + Vector3.UP * box.size.y
    var long := spear_from.basis * (high - low)
    var along := (global_basis.z * .8 - global_basis.x * .5).normalized()
    var middle := global_position - global_basis.x * .75 + along * .2
    var rise: Vector3 = Vector3(along.x, 0, along.z) * 1.1
    var a: float = world.height_at(middle.x - rise.x, middle.z - rise.z)
    var c: float = world.height_at(middle.x + rise.x, middle.z + rise.z)
    if is_nan(a) or is_nan(c):
        a = global_position.y
        c = a
    along = (Vector3(along.x, 0, along.z) * 2.2 + Vector3.UP * (c - a)).normalized()
    middle.y = (a + c) / 2. + .025
    var turned_ := Basis(Quaternion(long.normalized(), along)) * spear_from.basis
    spear_to = Transform3D(turned_, middle - turned_ * ((low + high) / 2.))
    down_spear.global_transform = spear_from
    spear_for = .6

func _as_before() -> void:
    mood = CALM
    feel(HOME)
    mood = CALM
    life = WAY.life
    worn = 0.
    get_child(0).basis = Basis.IDENTITY
    solid.get_child(0).set_deferred("disabled", false)

func shout(words: String) -> void:
    throat.stream = load(preload("res://talk/folk.gd").voice(kind, words))
    throat.pitch_scale = 1.
    throat.volume_db = 2.
    throat.play()

# ------------------------------------------------------------------ on his round

func _live(delta: float) -> void:
    var after := "_torch" if stick else ""
    clips.speed_scale = 1.
    look.active = away < 14.
    look.near = smoothstep(5.5, 3.2, away)
    if way.is_empty():
        play("idle" + after)
        _turn(post_way, delta, 3.)
        return
    if pause > 0. or _blocked():
        pause -= delta
        play("idle" + after)
        return
    play("walk" + after)
    _round(delta)
    settle()

## One step along the round.
func _round(delta: float) -> void:
    if pause > 0.:
        pause -= delta
        return
    var to := way[next] - global_position
    to.y = 0.
    rotation.y = lerp_angle(rotation.y, atan2(to.x, to.z), 1. - exp(-delta * 3.))
    var on := Vector3(sin(rotation.y), 0, cos(rotation.y)) if away < GONE else to.normalized()
    global_position += on * SPEED * delta
    if to.length() < .6:
        pause = way[next].y * randf_range(.8, 1.3)
        next = (next + 1) % way.size()

## Somebody stands in front of him. When two guards meet, one waits for the other.
func _blocked() -> bool:
    var ahead := global_basis.z
    var there: Array[Vector3] = [player.global_position]
    for other: Node3D in get_parent().get_children():
        if other.get_script() == get_script() and String(other.name) < String(name):
            there.append(other.global_position)
    for p in there:
        var to := p - global_position
        to.y = 0.
        if to.length() < 1.5 and to.normalized().dot(ahead) > .4:
            return true
    return false

func unseen() -> bool:
    var to := global_position - player.global_position
    to.y = 0.
    return away > 75. or not visible or to.normalized().dot(-player.global_basis.z) < .35

# ------------------------------------------------------------------ what happens to him

## The sword stays in his hand, for he will get up again.
func _dies(way_: Vector3) -> void:
    var had := in_hand.visible
    super(way_)
    in_hand.visible = had

func _lie(delta: float) -> void:
    var was := fell
    fell += delta
    if was < .95 and fell >= .95:
        camp.noise.play("thump", global_position + Vector3.UP * .2, 1., .7)
    lie(fell_way, delta)

## He does not run from anybody.
func _loses(much: float, way_: Vector3, bleeds: bool) -> void:
    life -= much
    if bleeds:
        camp.blood.drop(global_position + Vector3(way_.x, 0, way_.z) * randf_range(.1, .5), clampf(much * 2., .2, .9))
    if life <= 0.:
        camp.alarm(self, bleeds)
        _dies(way_)
        return
    worn = clampf(1. - life / WAY.life, 0., 1.) * .8
    camp.alarm(self, bleeds)

## Into the left hand, where the clips have closed the fingers for it.
func _light() -> void:
    var at := func(bone: String) -> Vector3: return skeleton.get_bone_global_rest(skeleton.find_bone(bone + "_l")).origin
    var wrist: Vector3 = at.call("hand")
    var along: Vector3 = (at.call("middle_01") - wrist).normalized()
    var over: Vector3 = (at.call("index_01") - at.call("pinky_01")).normalized()
    var palm := along.cross(over).normalized()
    if (at.call("thumb_03") - wrist).dot(palm) < 0.:
        palm = -palm
    var up: Vector3 = ((over - along * along.dot(over)).normalized() + along * .22).normalized()
    var side := up.cross(palm).normalized()
    var held := Transform3D(Basis(side, up, side.cross(up)), wrist + along * .072 + palm * .034 - up * .03)
    var on := BoneAttachment3D.new()
    on.name = "Torch"
    skeleton.add_child(on)
    on.bone_name = "hand_l"
    var paint := ShaderMaterial.new()
    paint.shader = preload("res://things/thing.gdshader")
    paint.set_shader_parameter("albedo", load("res://things/things_albedo.jpg"))
    stick = Things.model(&"torch", paint)
    on.add_child(stick)
    stick.transform = skeleton.get_bone_global_rest(skeleton.find_bone("hand_l")).affine_inverse() * held
    var fire := Torch.new()
    stick.add_child(fire)
    fire.process_mode = Node.PROCESS_MODE_INHERIT
    # He is to be seen coming by it from the other end of the street.
    for mesh: MeshInstance3D in on.find_children("*", "MeshInstance3D", true, false):
        mesh.visibility_range_end = GONE

func _douse() -> void:
    stick.get_parent().queue_free()
    stick = null

func _notification(what: int) -> void:
    # The player has gone indoors, where this one's light must not follow him.
    if what == NOTIFICATION_DISABLED and stick:
        _douse()
