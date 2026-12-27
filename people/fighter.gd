extends SkeletonModifier3D
## Holds a body in a fight: the hands go where the sword is, the feet stay where they were put, and the rest leans and
## turns as it is told. The fingers, eyes and lids are left to the clip. Angles are degrees: pitch forward, yaw to the
## left, roll to the right.

const STRIDE := .16 # how far a foot may be from its place before it steps
const ARM_LEFT := -.108 # where the left hand holds the grip

class Limb:
    var bones: PackedInt32Array
    var long: Array[float] = [0., 0.]

class Foot:
    var at := Vector3.ZERO
    var yaw := 0.
    var from := Vector3.ZERO
    var from_yaw := 0.
    var to := Vector3.ZERO
    var to_yaw := 0.
    var step := 1. # 1 stands, less is on its way

var hip := Vector3.ZERO
var pelvis := Vector3.ZERO
var spine := Vector3.ZERO
var head := Vector3.ZERO
var elbow: Array[Vector3] = [Vector3(.8, -.55, -.2), Vector3(-.85, -.4, -.35)] # left, right
var stance: Array[Vector3] = [Vector3(.05, 0, .25), Vector3(-.07, 0, -.19)] # from where the ankles are at rest
var toes: Array[float] = [2., -48.]
var sword := Transform3D.IDENTITY # in the world
var left_holds := 1.
var going := Vector3.ZERO # how the body moves over the ground
var ground: Callable # the height of the land at x, z
var feet: Array[Foot] = [Foot.new(), Foot.new()]
var turn: Array[float] = [0., 0.] # how far a foot that stands is turned on its toes, and
var lift: Array[float] = [0., 0.] # how far its heel is up
var standing := false
var sunk := 0.
# Where things are now, for whoever wants to hit them: in the world.
var joints := {}

var skeleton: Skeleton3D
var rest: Dictionary[StringName, Transform3D] = {}
var index: Dictionary[StringName, int] = {}
var parent: Dictionary[StringName, StringName] = {}
var now: Dictionary[StringName, Basis] = {} # turned from rest
var spot: Dictionary[StringName, Vector3] = {}
var hands := {} # side -> how a hand lies round a grip

func _ready() -> void:
    skeleton = get_skeleton()
    for i in skeleton.get_bone_count():
        var name_ := StringName(skeleton.get_bone_name(i))
        index[name_] = i
        rest[name_] = skeleton.get_bone_global_rest(i)
        var up := skeleton.get_bone_parent(i)
        parent[name_] = StringName(skeleton.get_bone_name(up)) if up >= 0 else &""
    for side: String in ["l", "r"]:
        var wrist := rest[StringName("hand_" + side)].origin
        var reach := (rest[StringName("middle_01_" + side)].origin - wrist).normalized()
        var across := rest[StringName("index_01_" + side)].origin - rest[StringName("pinky_01_" + side)].origin
        var palm := reach.cross(across.normalized()).normalized()
        if (rest[StringName("thumb_03_" + side)].origin - wrist).dot(palm) < 0.:
            palm = -palm
        across = (across - reach * across.dot(reach)).normalized()
        var shaft := (across + reach * .22).normalized()
        var flat := (palm - shaft * palm.dot(shaft)).normalized()
        hands[side] = {
            "centre": reach * .072 + palm * (.016 + .017), # from the wrist to the middle of the grip
            "hold": Basis(shaft.cross(flat), shaft, flat).transposed(),
        }

static func euler(a: Vector3) -> Basis:
    return Basis(Vector3.UP, deg_to_rad(a.y)) * Basis(Vector3.RIGHT, deg_to_rad(a.x)) * Basis(Vector3.BACK, deg_to_rad(a.z))

static func frame(way: Vector3, side: Vector3) -> Basis:
    var x := way.normalized()
    var y := (side - x * side.dot(x)).normalized()
    return Basis(x, y, x.cross(y))

func _follow(b: StringName) -> void:
    var p := parent[b]
    spot[b] = spot[p] + now[p] * (rest[b].origin - rest[p].origin)

## Put both feet down where they belong, at once.
func plant(root: Transform3D) -> void:
    for i in 2:
        var f := feet[i]
        f.at = _home(root, i)
        f.yaw = _facing(root) + deg_to_rad(toes[i])
        f.step = 1.
    standing = true

func _facing(root: Transform3D) -> float:
    return atan2(root.basis.z.x, root.basis.z.z)

func _home(root: Transform3D, i: int) -> Vector3:
    var ankle := rest[&"foot_l" if i == 0 else &"foot_r"].origin
    var p := root * (ankle + stance[i])
    var y: float = ground.call(p.x, p.z) if ground.is_valid() else root.origin.y
    p.y = (root.origin.y if is_nan(y) else y) + ankle.y
    return p

## One foot at a time goes to where the body needs it.
func walk(root: Transform3D, delta: float) -> void:
    if not standing:
        plant(root)
        return
    var facing := _facing(root)
    var quick := clampf(going.length() / 1.3, 0., 1.6)
    for i in 2:
        var f := feet[i]
        if f.step >= 1.:
            continue
        f.step = minf(1., f.step + delta / lerpf(.27, .19, minf(quick, 1.)))
        var home := _home(root, i) + going * .10
        f.to = f.to.lerp(Vector3(home.x, f.to.y, home.z), 1. - exp(-delta * 9.))
        var k := f.step * f.step * (3. - 2. * f.step)
        f.at = f.from.lerp(f.to, k) + Vector3.UP * sin(PI * f.step) * (.045 + .03 * quick)
        f.yaw = lerp_angle(f.from_yaw, f.to_yaw, k)
        # The other may lift as soon as this one is about to land.
        if f.step < .8 and (feet[1 - i].at - _home(root, 1 - i)).length() < STRIDE * 2.6:
            return
    var worst := -1
    var most := 1.
    for i in 2:
        var f := feet[i]
        if f.step < 1.:
            continue
        var home := _home(root, i)
        var off := Vector2(home.x - f.at.x, home.z - f.at.z)
        var turned := absf(angle_difference(f.yaw, facing + deg_to_rad(toes[i])))
        var need := off.length() / STRIDE + turned / .5
        # The leading foot goes first.
        if going.length() > .5:
            need *= 1. + .35 * signf((f.at - root.origin).dot(going))
        if need > most:
            most = need
            worst = i
    if worst >= 0:
        var f := feet[worst]
        f.from = f.at
        f.from_yaw = f.yaw
        f.to = _home(root, worst) + going * .16
        f.to_yaw = facing + deg_to_rad(toes[worst])
        f.step = 0.

func _bend(root: Vector3, target: Vector3, a: float, b: float, pole: Vector3) -> Array:
    var to := target - root
    var long := to.length()
    var way := to / maxf(long, 1e-5)
    long = clampf(long, absf(a - b) + .001, (a + b) * .9995)
    var on := (a * a - b * b + long * long) / (2. * long)
    var off := sqrt(maxf(a * a - on * on, 0.))
    var side := (pole - way * pole.dot(way)).normalized()
    return [root + way * on + side * off, root + way * long, side]

func _process_modification_with_delta(_delta: float) -> void:
    if not standing:
        return
    var inside := skeleton.global_transform.affine_inverse()
    now[&"Root"] = Basis.IDENTITY
    spot[&"Root"] = rest[&"Root"].origin
    spot[&"pelvis"] = rest[&"pelvis"].origin + hip
    now[&"pelvis"] = euler(pelvis)
    # Sink into a long step, so that both feet stay on the ground.
    var stretch := 0.
    for i in 2:
        var s := "l" if i == 0 else "r"
        var thigh := rest[StringName("thigh_" + s)].origin
        var calf := rest[StringName("calf_" + s)].origin
        var long := (calf - thigh).length() + (rest[StringName("foot_" + s)].origin - calf).length()
        var socket := spot[&"pelvis"] + now[&"pelvis"] * (thigh - rest[&"pelvis"].origin)
        stretch = maxf(stretch, (inside * feet[i].at - socket).length() - long * .99)
    sunk = lerpf(sunk, clampf(stretch * 1.4, 0., .16), .4)
    spot[&"pelvis"].y -= sunk
    var bones: Array[StringName] = [&"spine_01", &"spine_02", &"spine_03"]
    for i in 3:
        now[bones[i]] = euler(pelvis + spine * (i + 1.) / 3.)
        _follow(bones[i])
    var chest := pelvis + spine
    _follow(&"neck_01")
    now[&"neck_01"] = euler(chest + head * .4)
    _follow(&"head")
    now[&"head"] = euler(chest + head)
    var blade := inside * sword
    for i in 2:
        _arm(i, blade)
        _leg(i, inside)
    _write()
    var out := skeleton.global_transform
    joints = {
        "head": out * (spot[&"head"] + now[&"head"] * Vector3(0, .10, .02)), "neck": out * spot[&"neck_01"],
        "belly": out * (spot[&"pelvis"] + now[&"pelvis"] * Vector3(0, -.05, .02)), "chest": out * (spot[&"spine_03"] + now[&"spine_03"] * Vector3(0, .16, .02)),
        "shoulder_l": out * spot[&"upperarm_l"], "shoulder_r": out * spot[&"upperarm_r"], "elbow_l": out * spot[&"lowerarm_l"], "elbow_r": out * spot[&"lowerarm_r"],
        "hand_l": out * spot[&"hand_l"], "hand_r": out * spot[&"hand_r"],
        "hip_l": out * spot[&"thigh_l"], "hip_r": out * spot[&"thigh_r"], "knee_l": out * spot[&"calf_l"], "knee_r": out * spot[&"calf_r"],
        "foot_l": out * spot[&"foot_l"], "foot_r": out * spot[&"foot_r"],
    }

func _arm(i: int, blade: Transform3D) -> void:
    var held: Dictionary = hands["l" if i == 0 else "r"]
    var hold := blade.basis
    if i == 0:
        # The left palm faces the other way.
        hold = Basis(-hold.x, hold.y, -hold.z)
    var turned: Basis = hold * (held.hold as Basis)
    _reach(i, turned, blade.origin + blade.basis.y * (ARM_LEFT if i == 0 else 0.) - turned * (held.centre as Vector3))

## The arm that puts a hand there, turned like that.
func _reach(i: int, turned: Basis, wrist: Vector3) -> void:
    var s := "l" if i == 0 else "r"
    var collar := StringName("clavicle_" + s)
    var upper := StringName("upperarm_" + s)
    var fore := StringName("lowerarm_" + s)
    var hand := StringName("hand_" + s)
    _follow(collar)
    # The shoulder rises and comes forward to help a long reach.
    now[collar] = now[&"spine_03"]
    _follow(upper)
    var a := (rest[fore].origin - rest[upper].origin).length()
    var b := (rest[hand].origin - rest[fore].origin).length()
    var far := (wrist - spot[upper]).length() / (a + b)
    if far > .86:
        var arm := spot[upper] - spot[collar]
        var axis := arm.cross(wrist - spot[upper])
        if axis.length() > 1e-4:
            now[collar] = Basis(axis.normalized(), minf((far - .86) * 2.2, .42)) * now[collar]
            _follow(upper)
    var bent := _bend(spot[upper], wrist, a, b, elbow[i])
    var back := Vector3(0, 0, -1)
    now[upper] = frame(bent[0] - spot[upper], bent[2]) * frame(rest[fore].origin - rest[upper].origin, back).transposed()
    spot[fore] = bent[0]
    now[fore] = frame(bent[1] - bent[0], bent[2]) * frame(rest[hand].origin - rest[fore].origin, back).transposed()
    # The forearm takes part of the wrist's twist.
    var axis_ := (rest[hand].origin - rest[fore].origin).normalized()
    var rel := (now[fore].transposed() * turned).get_rotation_quaternion()
    now[fore] = now[fore] * Basis(axis_, wrapf(2. * atan2(Vector3(rel.x, rel.y, rel.z).dot(axis_), rel.w), -PI, PI) * .6)
    spot[hand] = bent[1]
    now[hand] = turned

func _leg(i: int, inside: Transform3D) -> void:
    var s := "l" if i == 0 else "r"
    var thigh := StringName("thigh_" + s)
    var calf := StringName("calf_" + s)
    var foot := StringName("foot_" + s)
    var ball := StringName("ball_" + s)
    _follow(thigh)
    var f := feet[i]
    var ankle := inside * f.at
    var yaw := f.yaw - _facing(skeleton.global_transform)
    var lies := (rest[ball].origin - rest[foot].origin).normalized()
    var flat := Basis(Vector3.UP, yaw - atan2(lies.x, lies.z))
    if turn[i]:
        ankle += flat * (rest[ball].origin - rest[foot].origin)
        yaw += deg_to_rad(turn[i])
        flat = Basis(Vector3.UP, yaw - atan2(lies.x, lies.z))
        ankle -= flat * (rest[ball].origin - rest[foot].origin)
    now[foot] = flat
    var a := (rest[calf].origin - rest[thigh].origin).length()
    var b := (rest[foot].origin - rest[calf].origin).length()
    # A leg that cannot reach goes up on its toes. So does one that is swinging.
    var over := (ankle - spot[thigh]).length() - (a + b) * .985
    var heel := maxf(clampf(over * 7., 0., .75), deg_to_rad(lift[i]))
    if f.step < 1.:
        heel = maxf(heel, sin(PI * f.step) * .28)
    if heel > .01:
        var toe := ankle + flat * (rest[ball].origin - rest[foot].origin)
        now[foot] = Basis((flat * Vector3.RIGHT).normalized(), heel) * flat
        ankle = toe - now[foot] * (rest[ball].origin - rest[foot].origin)
    var way := Vector3(sin(yaw), 0, cos(yaw))
    var bent := _bend(spot[thigh], ankle, a, b, way + Vector3(0, 0, .5))
    now[thigh] = frame(bent[0] - spot[thigh], bent[2]) * frame(rest[calf].origin - rest[thigh].origin, Vector3(0, 0, 1)).transposed()
    spot[calf] = bent[0]
    now[calf] = frame(bent[1] - bent[0], bent[2]) * frame(rest[foot].origin - rest[calf].origin, Vector3(0, 0, 1)).transposed()
    spot[foot] = bent[1]
    now[ball] = flat if f.step >= 1. else now[foot]

func _write() -> void:
    var above := rest[&"Root"].affine_inverse()
    skeleton.set_bone_pose_position(index[&"pelvis"], above * spot[&"pelvis"])
    for b: StringName in now:
        if b == &"Root":
            continue
        var p := parent[b]
        var mine := now[b] * rest[b].basis
        var theirs := now[p] * rest[p].basis if now.has(p) else rest[p].basis
        skeleton.set_bone_pose_rotation(index[b], (theirs.inverse() * mine).get_rotation_quaternion())
