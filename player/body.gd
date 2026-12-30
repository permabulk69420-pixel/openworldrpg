extends Node3D
## The player's own body, without a head or hands: the sleeves end round the wrists of the hands that are there already.
## The headset only knows where the head and the hands are. The chest hangs from the neck, the arms are solved from
## shoulder to wrist with a guess at the elbow, and the feet step along underneath wherever the rest goes.
## Inside the skeleton the body faces +z and its left is +x.

const EYES := 1.64 # how high they are on the body as it was made
const SET_BACK := .075 # it stands a little behind where it really is, so that one does not look into it
const TWIST := [.30, .92] # how much of the wrist's turn the forearm takes along at the elbow, and the end of the sleeve
const REACH := Vector3(0, .156, -.988) # from the wrist to the middle knuckle, in the hand
const SPINE := ["spine_01", "spine_02", "spine_03"]
const STEP := .22
const BENDS := [.45, .8, 1.] # how much of a stoop has come together by each of them

class Foot:
    var at: Vector3 # on the ground, below the ankle
    var from: Vector3
    var yaw := 0.
    var from_yaw := 0.
    var gone := 1. # how much of its step it has made
    var up := 0. # how far it is lifted

@export var hands: Node3D
@export var carry: Node3D
@export var player: CharacterBody3D
@export var head: Node3D

var skeleton: Skeleton3D
var paints: Array[ShaderMaterial] = []
var pieces := {} # the meshes, by what can be worn. The skin at the neck and the wrists is always there
var ids := {}
var rest := {} # where each bone lies in the body as it was made
var now := {} # and where it is
var pivot: Vector3 # the top of the neck
var tall := 0. # how high the player's eyes are when he stands up straight
var feet: Array[Foot] = [Foot.new(), Foot.new()]
var elbows: Array[Vector3] = [Vector3.BACK, Vector3.BACK]
var bends: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # where the elbows are in the world
var turned := 0. # how far the chest has turned, to give one arm more reach than the other
var pace := Vector3.ZERO
var was := Vector3.INF
var astride: Array = [] # on a horse, where the soles of the feet are

func _ready() -> void:
    process_priority = 18 # when everything that moves a hand has done so
    top_level = true
    var model: Node3D = load("res://people/you.glb").instantiate()
    add_child(model)
    skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
    for from: String in ["you", "you_armour"]:
        var paint := ShaderMaterial.new()
        paint.shader = preload("body.gdshader")
        paint.set_shader_parameter("albedo", load("res://people/%s_albedo.jpg" % from))
        paint.set_shader_parameter("relief", load("res://people/%s_normal.jpg" % from))
        paints.append(paint)
        var part: Node3D = model if from == "you" else load("res://people/%s.glb" % from).instantiate()
        for mesh: MeshInstance3D in part.find_children("*", "MeshInstance3D", true, false):
            mesh.material_override = paint
            mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
            mesh.extra_cull_margin = 1.
            mesh.lod_bias = 4.
            pieces[StringName(mesh.name)] = mesh
            if part != model:
                # They were all made on the same bones.
                mesh.get_parent().remove_child(mesh)
                mesh.owner = null
                skeleton.add_child(mesh)
                mesh.skeleton = NodePath("..")
        if part != model:
            part.free()
    for i in skeleton.get_bone_count():
        ids[skeleton.get_bone_name(i)] = i
        rest[skeleton.get_bone_name(i)] = skeleton.get_bone_global_rest(i)
    var eye: Vector3 = (_rest("eye_l") + _rest("eye_r")) / 2.
    pivot = eye + Vector3(0, -.09, -.09)

func dress(on: Array) -> void:
    for what: StringName in pieces:
        pieces[what].visible = what == &"skin" or what in on

func _rest(bone: String) -> Vector3:
    return rest[bone].origin

func _process(delta: float) -> void:
    visible = not player.immersive or head.position.length() > .2
    if not visible:
        return
    var up: Node3D = head.get_parent()
    var eyes := clampf(head.position.y + player.raised, 1.45, 1.95)
    if tall == 0.:
        tall = eyes
    tall = maxf(tall, lerpf(tall, eyes, 1. - exp(-delta * 1.5)))
    var size := clampf(tall / EYES, .88, 1.14)
    var trunk: Transform3D = carry.trunk()
    var face := trunk.basis.orthonormalized() * Basis(Vector3.UP, PI)
    var floor_ := player.global_position.y
    var ground := Vector3(trunk.origin.x, floor_, trunk.origin.z)
    global_transform = Transform3D(face.scaled(Vector3.ONE * size), ground - face.z * (pivot.z * size + SET_BACK))
    _trunk(to_local(trunk.origin - face.z * SET_BACK), delta)
    for i in 2:
        _arm(i, delta)
    if astride:
        for i in 2:
            feet[i].at = astride[i].origin
            feet[i].yaw = astride[i].basis.get_euler().y + PI
            feet[i].up = 0.
            feet[i].gone = 1.
        was = Vector3.INF
    else:
        _walk(delta, face, size)
    for i in 2:
        _leg(i, face)
    _show()

# ------------------------------------------------------------------ the chest

## From a stoop or a crouch: some of it is in the knees and some in the back.
func _trunk(neck: Vector3, delta: float) -> void:
    var reach := 0.
    if hands.hands[0].visible and hands.hands[1].visible:
        reach = to_local(hands.hands[0].global_position).z - to_local(hands.hands[1].global_position).z
    turned = lerpf(turned, clampf((absf(reach) - .12) * .9, 0., .55) * signf(reach), 1. - exp(-delta * 9.))
    var low := clampf(pivot.y - neck.y, -.06, 1.1)
    var hip := _rest("pelvis") + Vector3(0, -low * .80, -.42 * low * smoothstep(0., .25, low))
    hip.y = maxf(hip.y, .30)
    var from := _rest("neck_01") - _rest("pelvis")
    var top := neck + _rest("neck_01") - pivot
    var bend := Basis(Quaternion(from.normalized(), (top - hip).normalized()))
    now["pelvis"] = Transform3D(Basis.IDENTITY.slerp(bend, .3) * rest["pelvis"].basis, hip)
    var last := "pelvis"
    for k in 3:
        var turn := Basis.IDENTITY.slerp(bend, BENDS[k]) * Basis(Vector3.UP, -turned * (k + 1) / 3.)
        now[SPINE[k]] = Transform3D(turn * rest[SPINE[k]].basis, _on(last, SPINE[k]))
        last = SPINE[k]
    now["neck_01"] = Transform3D(bend * rest["neck_01"].basis, _on(last, "neck_01"))
    # What is left over the hips make good.
    var off: Vector3 = top - now["neck_01"].origin
    for bone in ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01"]:
        now[bone].origin += off

## Where a bone is when the one it hangs on has moved.
func _on(parent: String, bone: String) -> Vector3:
    return now[parent] * (rest[parent].affine_inverse() * _rest(bone))

# ------------------------------------------------------------------ the arms

func _arm(i: int, delta: float) -> void:
    var s := "l" if i == 0 else "r"
    var out := 1. if i == 0 else -1.
    var hand: Node3D = hands.hands[i]
    var chest: Basis = now["spine_03"].basis * rest["spine_03"].basis.inverse()
    var root := _on("spine_03", "clavicle_" + s)
    var arm := _on("spine_03", "upperarm_" + s)
    var one := _rest("upperarm_" + s).distance_to(_rest("lowerarm_" + s))
    var two := _rest("lowerarm_" + s).distance_to(_rest("hand_" + s))
    var wrist := arm + chest * Vector3(out * .10, -.50, .06)
    var look := Basis.IDENTITY
    var known := hand.visible
    if known:
        wrist = to_local(hand.skeleton.global_transform * hand.skeleton.get_bone_global_pose(0).origin)
        look = (global_basis.orthonormalized().inverse() * hand.global_basis.orthonormalized() * hand.correction.basis).orthonormalized()
    # The shoulder comes along when the hand goes far or high.
    var far := arm.distance_to(wrist) / (one + two)
    var lift := .10 + .34 * smoothstep(.75, 1.05, far) + .10 * smoothstep(-.05, .35, wrist.y - arm.y)
    var swing := Basis.IDENTITY.slerp(Basis(Quaternion((arm - root).normalized(), (wrist - root).normalized())), lift if known else 0.)
    now["clavicle_" + s] = Transform3D(swing * chest * rest["clavicle_" + s].basis, root)
    arm = root + swing * (arm - root)
    # Longer arms than the body has: the sleeves give.
    var gap := arm.distance_to(wrist)
    var give := maxf(1., gap / ((one + two) * .998))
    one *= give
    two *= give
    # The elbow hangs down and back, goes out when the hand is raised, and follows the side of the little finger.
    var high := smoothstep(-.25, .12, wrist.y - arm.y)
    var to := chest * Vector3(out * .40, -1., -.50).normalized().lerp(Vector3(out * .85, -.42, -.35).normalized(), high)
    if known:
        to += look * Vector3.DOWN * .55
        # Behind the shoulder it points up and forward.
        var ahead := wrist.z - arm.z
        to += Vector3(out * .3, .5, .7) * high * smoothstep(0., -.12, ahead)
    # Across the chest it has to go round the ribs.
    to += Vector3(out, 0, 0) * .6 * smoothstep(0., -.30, (wrist.x - arm.x) * out)
    var along := (wrist - arm) / maxf(gap, .001)
    if known and carry.holds[i] == &"arrow":
        to = to.normalized().lerp(_level(arm, along, gap, one, two, out), high * smoothstep(.46, .32, gap) * smoothstep(-.04, .08, wrist.z - arm.z))
    elif known:
        to = _straight(arm, wrist, along, gap, one, two, to, look * REACH)
    elbows[i] = elbows[i].lerp(to.normalized(), 1. - exp(-delta * 16.))
    var side := elbows[i] - along * elbows[i].dot(along)
    side = side.normalized() if side.length() > .02 else Vector3.DOWN
    var joint := _joint(arm, along, gap, one, two, side)
    bends[i] = to_global(joint)
    now["upperarm_" + s] = Transform3D(_turn(joint - arm, side, _rest("lowerarm_" + s) - _rest("upperarm_" + s), Vector3.FORWARD) * rest["upperarm_" + s].basis, arm)
    var fore := _rest("hand_" + s) - _rest("lowerarm_" + s)
    var turn := _turn(wrist - joint, side, fore, Vector3.FORWARD)
    var twist := _twist(turn.inverse() * _palm(s, look), fore.normalized()) if known else 0.
    var cuff := turn * Basis(fore.normalized(), twist * TWIST[1])
    turn = turn * Basis(fore.normalized(), twist * TWIST[0])
    now["lowerarm_" + s] = Transform3D(turn * rest["lowerarm_" + s].basis, joint)
    now["hand_" + s] = Transform3D(cuff * rest["hand_" + s].basis, wrist)

## The elbow may be a bit further round than one would guess, if that makes for a straighter wrist.
func _straight(arm: Vector3, wrist: Vector3, along: Vector3, gap: float, one: float, two: float, to: Vector3, reach: Vector3) -> Vector3:
    var side := to.normalized()
    side -= along * side.dot(along)
    if side.length() < .05:
        return to
    side = side.normalized()
    var bad: Array[float] = []
    var best := 0
    for k in 9:
        var a := (k - 4) * STEP
        var fore := (wrist - _joint(arm, along, gap, one, two, side.rotated(along, a))).normalized()
        bad.append(pow(fore.angle_to(reach) / .40, 2.) + pow(a / .65, 2.))
        if bad[k] < bad[best]:
            best = k
    var by := (best - 4.) * STEP
    if best > 0 and best < 8:
        var bow := bad[best - 1] + bad[best + 1] - 2. * bad[best]
        if bow > .0001:
            by += STEP * .5 * (bad[best - 1] - bad[best + 1]) / bow
    return side.rotated(along, by)

## Drawing a bow the elbow goes back, level with the arrow or a little above it.
func _level(arm: Vector3, along: Vector3, gap: float, one: float, two: float, out: float) -> Vector3:
    var back := Vector3(out * .5, 0, -1.)
    back = (back - along * back.dot(along)).normalized()
    var best := back
    var miss := INF
    for k in range(-6, 7):
        var side := back.rotated(along, k * .2)
        var off := absf(_joint(arm, along, gap, one, two, side).y - arm.y - along.y * gap - .02) + absf(k) * .004
        if off < miss:
            miss = off
            best = side
    return best

func _joint(root: Vector3, along: Vector3, gap: float, one: float, two: float, side: Vector3) -> Vector3:
    gap = clampf(gap, absf(one - two) + .001, (one + two) * .9995)
    var a := (one * one - two * two + gap * gap) / (2. * gap)
    return root + along * a + side * sqrt(maxf(one * one - a * a, 0.))

## The turn that takes `was_along` to `along`, and what was towards `was_side` towards `side`.
func _turn(along: Vector3, side: Vector3, was_along: Vector3, was_side: Vector3) -> Basis:
    return _frame(along, side) * _frame(was_along, was_side).transposed()

func _frame(x: Vector3, y: Vector3) -> Basis:
    x = x.normalized()
    y = (y - x * y.dot(x)).normalized()
    return Basis(x, y, x.cross(y))

## How the hand that is there has turned from the one the body was made with. Its fingers go along -z, its thumb is at +y.
func _palm(s: String, look: Basis) -> Basis:
    var at := _rest("hand_" + s)
    return _turn(look * Vector3.FORWARD, look * Vector3.UP, _rest("middle_01_" + s) - at, _rest("index_01_" + s) - _rest("pinky_01_" + s))

func _twist(turn: Basis, axis: Vector3) -> float:
    var q := turn.get_rotation_quaternion()
    return wrapf(2. * atan2(Vector3(q.x, q.y, q.z).dot(axis), q.w), -PI, PI)

# ------------------------------------------------------------------ the legs

## Each foot stays where it is until the body has left it behind, then steps to where the body will be.
func _walk(delta: float, face: Basis, size: float) -> void:
    var hip: Vector3 = global_transform * now["pelvis"].origin
    hip.y = player.global_position.y
    if was == Vector3.INF or was.distance_to(hip) > 1.2:
        pace = Vector3.ZERO
        for i in 2:
            feet[i].at = _ground(_home(i, hip, face, size))
            feet[i].yaw = face.get_euler().y
            feet[i].gone = 1.
    else:
        var moved := (hip - was) / maxf(delta, .001)
        moved.y = 0.
        pace = pace.lerp(moved.limit_length(7.), 1. - exp(-delta * 12.))
    was = hip
    var fast := pace.length()
    var long := clampf(.40 - .035 * fast, .20, .40)
    var yaw := face.get_euler().y
    var worst := -1
    var most := 0.
    for i in 2:
        var f := feet[i]
        var home := _home(i, hip, face, size)
        if f.gone < 1.:
            f.gone = minf(1., f.gone + delta / long)
            var goal := home + (pace * long * (1. - f.gone + .5)).limit_length(.55)
            var e := smoothstep(0., 1., f.gone)
            var to := Vector3(goal.x, f.at.y, goal.z)
            if f.gone < .8:
                f.at.y = lerpf(f.at.y, _ground(goal).y, 1. - exp(-delta * 18.))
            f.at.x = lerpf(f.from.x, to.x, e)
            f.at.z = lerpf(f.from.z, to.z, e)
            f.yaw = lerp_angle(f.from_yaw, yaw, e)
            f.up = sin(PI * f.gone) * minf(.05 + .035 * fast, .17)
            continue
        f.up = 0.
        var off := Vector2(f.at.x - home.x, f.at.z - home.z).length()
        var bad := maxf(off / maxf(.11, fast * long * .45), absf(angle_difference(f.yaw, yaw)) / .6)
        bad = maxf(bad, absf(f.at.y - hip.y) / .45)
        if bad > 1. and bad > most:
            most = bad
            worst = i
    if worst >= 0 and feet[1 - worst].gone > (.55 if fast > 2.6 else .92):
        var f := feet[worst]
        f.from = f.at
        f.from_yaw = f.yaw
        f.gone = 0.

func _home(i: int, hip: Vector3, face: Basis, size: float) -> Vector3:
    return hip + face * Vector3((1. if i == 0 else -1.) * .105, 0, .05) * size

func _ground(at: Vector3) -> Vector3:
    var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * .45, at + Vector3.DOWN * .45, player.collision_mask, [player.get_rid()])
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    return hit.position if not hit.is_empty() else at

func _leg(i: int, face: Basis) -> void:
    var s := "l" if i == 0 else "r"
    var f := feet[i]
    var hips: Basis = now["pelvis"].basis * rest["pelvis"].basis.inverse()
    var root := _on("pelvis", "thigh_" + s)
    var one := _rest("thigh_" + s).distance_to(_rest("calf_" + s))
    var two := _rest("calf_" + s).distance_to(_rest("foot_" + s))
    var turn := Basis(Vector3.UP, f.yaw - face.get_euler().y + (.12 if i == 0 else -.12))
    # Up on the toes as it leaves the ground, down on the heel as it comes back.
    var tip := 0.
    if f.gone < 1.:
        tip = sin(TAU * f.gone) * minf(.12 + .16 * pace.length(), .75)
    var ankle := to_local(f.at + Vector3.UP * f.up) + Vector3(0, _rest("foot_" + s).y + maxf(tip, 0.) * .10, 0)
    var ahead := (turn * Vector3.BACK + hips * Vector3.BACK * .5 + (Vector3(1. if i == 0 else -1., 0, 0) * 2.2 if astride else Vector3.ZERO)).normalized()
    var gap := clampf(root.distance_to(ankle), .05, (one + two) * .999)
    var along := (ankle - root).normalized()
    var side := (ahead - along * ahead.dot(along)).normalized()
    var knee := _joint(root, along, gap, one, two, side)
    ankle = root + along * gap
    now["thigh_" + s] = Transform3D(_turn(knee - root, side, _rest("calf_" + s) - _rest("thigh_" + s), Vector3.BACK) * rest["thigh_" + s].basis, root)
    now["calf_" + s] = Transform3D(_turn(ankle - knee, side, _rest("foot_" + s) - _rest("calf_" + s), Vector3.BACK) * rest["calf_" + s].basis, knee)
    now["foot_" + s] = Transform3D(turn * Basis(Vector3.RIGHT, tip) * rest["foot_" + s].basis, ankle)

# ------------------------------------------------------------------

func _show() -> void:
    for bone: String in now:
        var i: int = ids[bone]
        var up := skeleton.get_bone_parent(i)
        var over := String(skeleton.get_bone_name(up)) if up >= 0 else ""
        var under: Transform3D = now.get(over, rest.get(over, Transform3D.IDENTITY))
        var t: Transform3D = under.affine_inverse() * now[bone]
        skeleton.set_bone_pose_position(i, t.origin)
        skeleton.set_bone_pose_rotation(i, t.basis.get_rotation_quaternion())
