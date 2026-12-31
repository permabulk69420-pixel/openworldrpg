extends Node3D
## One of the townspeople: a body with its clips, who looks at the player when he comes close.

const Pace := preload("pace.gd")
const FULL := 9. # metres within which the detailed body is drawn
const GONE := 110.
const LOOSE := ["spear", "hilt", "mug", "sits", "stands"] # meshes that are not always seen

var kind: String
var world: Node3D
var player: Node3D # the player's head
var clips: AnimationPlayer
var look: SkeletonModifier3D
var skeleton: Skeleton3D
var paints: Array[ShaderMaterial] = []
var shadow: MeshInstance3D
var away := INF
var solid: AnimatableBody3D
var settled := false
var hours := Vector2(6.2, 20.6) # when he is out and about
var home := false # he has gone in for the night
var next_light := 0.
var sharp := false # what he does goes by his own hand, so he needs every pose
var minding := "" # what he does while somebody talks to him, in place of his work
var travel := Vector3.ZERO # how he moves
var law: Node3D # law.gd, if he is one of those it looks after
var scare: RefCounted # struck.gd, from when he has been hit until it is settled
var pieces := {} # what he can put out of his hands: a mesh of its own

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    kind = name_
    name = name_
    world = world_
    player = player_
    var body: Node3D = load("res://people/%s.glb" % kind).instantiate()
    add_child(body)
    clips = body.find_children("*", "AnimationPlayer", true, false)[0]
    skeleton = body.find_children("*", "Skeleton3D", true, false)[0]
    for clip in clips.get_animation_list():
        if clip in ["idle", "guard", "work", "walk", "idle_torch", "walk_torch"]:
            clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        for i in mesh.mesh.get_surface_count():
            var hair := mesh.mesh.surface_get_material(i).resource_name.ends_with("_hair")
            var m := ShaderMaterial.new()
            m.shader = preload("hair.gdshader") if hair else preload("person.gdshader")
            m.set_shader_parameter("albedo", load("res://people/%s%s" % [kind, "_hair.png" if hair else "_albedo.jpg"]))
            if not hair:
                m.set_shader_parameter("relief", load("res://people/%s_normal.jpg" % kind))
            mesh.set_surface_override_material(i, m)
            paints.append(m)
        var far := String(mesh.name).ends_with("LOD1")
        var loose := String(mesh.name) in LOOSE
        if loose:
            pieces[String(mesh.name)] = mesh
        mesh.visibility_range_begin = FULL if far else 0.
        mesh.visibility_range_end = GONE if far or loose else FULL
    stands(false)
    look = preload("look.gd").new()
    look.target = player
    skeleton.add_child(look)
    shadow = MeshInstance3D.new()
    var lie := PlaneMesh.new()
    lie.size = Vector2(2.75, 1.05)
    lie.center_offset = Vector3(1.2, 0, 0)
    lie.subdivide_width = 3
    shadow.mesh = lie
    var dark := ShaderMaterial.new()
    dark.shader = preload("shadow.gdshader")
    dark.set_shader_parameter("shape", load("res://art/shadow.png"))
    shadow.material_override = dark
    shadow.top_level = true
    shadow.visibility_range_end = 45.
    add_child(shadow)
    # Solid enough not to be walked through.
    solid = AnimatableBody3D.new()
    var shape := CollisionShape3D.new()
    var round_ := CapsuleShape3D.new()
    round_.radius = .24
    round_.height = 1.7
    shape.shape = round_
    shape.position.y = .85
    solid.add_child(shape)
    add_child(solid)
    play("idle", randf() * 4.)

## One who mostly sits has his clothes made for that, and others for standing. Without his mug, too.
func stands(on: bool) -> void:
    for piece: String in pieces:
        if piece in ["mug", "sits", "stands"]:
            (pieces[piece] as Node3D).visible = (piece == "stands") == on

func play(clip: String, from := -1.) -> void:
    if clips.has_animation(clip) and clips.current_animation != clip:
        clips.play(clip, .35)
        if from >= 0.:
            clips.seek(fmod(from, clips.get_animation(clip).length))

## Learns to run and to fall, which only a few were made with. See tools/moves.gd.
func learn() -> void:
    var file := "res://people/moves/%s.res" % kind
    if clips.has_animation("fall_back") or not ResourceLoader.exists(file):
        return
    var more: AnimationLibrary = load(file)
    for clip in more.get_animation_list():
        if not clips.has_animation(clip):
            clips.get_animation_library("").add_animation(clip, more.get_animation(clip))

## What of him can be hit: [name, one end, other end, how thick].
func body() -> Array:
    var j := {}
    for part: Array in [["head", "head"], ["neck", "neck_01"], ["belly", "pelvis"], ["chest", "spine_03"], ["shoulder", "upperarm"], ["elbow", "lowerarm"], ["hand", "hand"], ["hip", "thigh"], ["knee", "calf"], ["foot", "foot"]]:
        for side: String in (["_l", "_r"] if part[0] in ["shoulder", "elbow", "hand", "hip", "knee", "foot"] else [""]):
            j[part[0] + side] = skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone(part[1] + side)).origin
    j.head += Vector3.UP * .10
    j.chest += Vector3.UP * .16
    return limbs(j)

static func limbs(j: Dictionary) -> Array:
    return [
        ["head", j.head, j.neck, .115], ["chest", j.chest, j.belly, .165], ["shoulder", j.shoulder_l, j.shoulder_r, .10],
        ["arm", j.shoulder_l, j.elbow_l, .06], ["arm", j.shoulder_r, j.elbow_r, .06], ["arm", j.elbow_l, j.hand_l, .05], ["arm", j.elbow_r, j.hand_r, .05],
        ["leg", j.hip_l, j.knee_l, .085], ["leg", j.hip_r, j.knee_r, .085], ["leg", j.knee_l, j.foot_l, .06], ["leg", j.knee_r, j.foot_r, .06],
    ]

## Can he be hit? Not when he lies on the ground already.
func alive() -> bool:
    return scare == null or scare.up()

func spoil(_fast: float) -> void:
    pass

## A blow with something. `edge` is 1 for iron.
func hurt(where: String, way: Vector3, fast: float, edge := 0.) -> void:
    if law and alive():
        law.struck(self, where, way, clampf(fast / 9., .25, 1.3), edge, true)

## An arrow.
func shot(where: String, way: Vector3, fast: float) -> void:
    if law and alive():
        law.struck(self, where, way, clampf((fast - 8.) / 26., .3, 1.4), 1., true)

## Lies where he fell, on ground that may slope. `fell_way` is -1 on his back and 1 on his face.
func lie(fell_way: float, delta: float) -> void:
    var y: float = world.floor_at(global_position.x, global_position.z)
    if is_nan(y):
        return
    var over := func(d: Vector3) -> float:
        var h: float = world.floor_at(global_position.x + d.x, global_position.z + d.z)
        return h if not is_nan(h) else y
    var x := global_basis.x
    var z := global_basis.z
    var lies := z * .9 * fell_way # his head is that way
    var up: Vector3 = (z * fell_way * 1.6 + Vector3.UP * (over.call(z * fell_way * 1.6) - y)).cross(x * .8 * fell_way + Vector3.UP * (over.call(x * .4 * fell_way) - over.call(-x * .4 * fell_way))).normalized()
    var to := Quaternion(Vector3.UP, (global_basis.inverse() * up).normalized())
    var b: Node3D = get_child(0)
    b.basis = Basis(b.basis.get_rotation_quaternion().slerp(to, 1. - exp(-delta * 6.)))
    global_position.y = y
    var long := lies.normalized()
    shadow.global_transform = Transform3D(Basis(long * .74, up, long.cross(up)), global_position + up * .025)
    (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", .75)

## And stands up straight again.
func unlie(delta: float) -> void:
    var b: Node3D = get_child(0)
    b.basis = Basis(b.basis.get_rotation_quaternion().slerp(Quaternion.IDENTITY, 1. - exp(-delta * 5.)))

## Put the feet on the ground, take the light of the place, and lay the shadow down. False while the land is not there.
func settle(floor_ := 0.) -> bool:
    var y: float = world.floor_at(global_position.x, global_position.z)
    if is_nan(y):
        return false
    global_position.y = y + floor_
    var light: Vector3 = world.light_at(global_position)
    for m in paints:
        m.set_shader_parameter("shade", Vector3(light.x, maxf(light.y, .42), light.z))
    var out: Vector3 = -world.sun_way
    out.y = 0.
    # How long it is for how high the sun stands: the picture is drawn for 37 degrees.
    var long := clampf(out.length() / maxf(world.sun_way.y, .05) / 1.32, .35, 2.2)
    out = out.normalized()
    var tip := global_position + out * 2.
    var side := global_position + out.cross(Vector3.UP) * .5
    var rise: float = world.floor_at(tip.x, tip.z)
    var lean: float = world.floor_at(side.x, side.z)
    var x := (Vector3(tip.x, rise + floor_, tip.z) - global_position).normalized() if not is_nan(rise) else out
    var z := (Vector3(side.x, lean + floor_, side.z) - global_position).normalized() if not is_nan(lean) else out.cross(Vector3.UP)
    var up := z.cross(x).normalized()
    shadow.global_transform = Transform3D(Basis(x * long, up, x.cross(up)), global_position + up * .03)
    (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", light.x * world.glare)
    return true

## Nobody works at three in the morning. They come and go while the player is looking the other way.
func turned_in() -> bool:
    var due: bool = (world.hour < hours.x or world.hour > hours.y) and not busy()
    if due != home:
        var to := global_position - player.global_position
        to.y = 0.
        if to.length() > 75. or to.length() > 2. and to.normalized().dot(-player.global_basis.z) < .35 or not settled and not home:
            home = due
            solid.get_child(0).disabled = home
            settled = false
            visible = false
            clips.active = false
            global_position.y = -300. if home else 0.
    return home

## Has he something to finish first.
func busy() -> bool:
    return minding != "" or scare != null

func _process(delta: float) -> void:
    if turned_in():
        return
    away = global_position.distance_to(player.global_position)
    var awake := away < GONE
    visible = awake and settled
    clips.active = awake
    if not awake:
        settled = false
        if scare:
            scare.over() # nobody is there to see how he gets back
        return
    if not sharp:
        Pace.keep(clips, away, delta)
    elif clips.callback_mode_process != AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE:
        clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE # he may have been slowed down before
    next_light -= delta
    if not settled or next_light < 0.:
        next_light = .5 # the light changes with the hour
        settled = settle(get_meta("floor", 0.)) or settled
    look.active = away < 14. or look.nod > 0.
    look.near = smoothstep(5.5, 3.2, away)
    if scare:
        scare.act(delta)
        return
    if minding:
        play(minding)
        return
    act(delta)

## What this person does. Each kind has its own.
func act(_delta: float) -> void:
    pass
