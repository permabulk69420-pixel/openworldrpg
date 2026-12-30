extends Node3D
## The round shield. It hangs on the practice rack until somebody takes it. Whoever's cut meets it is stopped, and it gives
## way a little in the hand. It is the only thing that stops a blow with a man's whole weight behind it.

const Feel := preload("feel.gd")
const Loose := preload("loose.gd")
const Combat := preload("combat.gd")
const HANDLE := Vector3(0, 0, .08) # from the middle of the board to the grip behind it
const TAKES := .24 # a hand this near its middle can take it from your side
const WIDE := .345 # from the middle to the rim, and a finger more
const RACKED := Vector3(-.47, -.33, .235) # from where the practice sword hangs: along the rack, up, and out from it

enum {STAND, HELD, SIDE, LOOSE, BAG}

@export var world: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var player: CharacterBody3D

var state := STAND
var hand := -1
var side := 0 # the hip it hangs at
var stand := Transform3D.IDENTITY
var pose := Transform3D.IDENTITY
var speed := Vector3.ZERO # of the hand
var given := Vector3.ZERO # how far it has been driven back, and
var gives := Vector3.ZERO # how fast
var near: Array[bool] = [false, false]
var body: Node3D
var paint: ShaderMaterial
var fallen: Loose
var still := false # the book is open
var away := false # it lies in a chest
var rang := 0. # seconds since it was last struck

func _ready() -> void:
    process_priority = 8 # after the hands and before the swords
    body = preload("round.glb").instantiate()
    add_child(body)
    paint = Combat.paint_of(&"round")
    for mesh: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = paint
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        mesh.visibility_range_end = 60.
    combat.shield = self
    if not combat.is_node_ready():
        await combat.ready
    var rack: Transform3D = combat.rack
    var along := Vector3(rack.basis.x.x, 0, rack.basis.x.z).normalized()
    var out := along.cross(Vector3.UP)
    # Its front looks along -Z, away from the rack, and it leans back a little.
    stand = Transform3D(Basis(Vector3.UP.cross(-out), Vector3.UP, -out) * Basis(Vector3.RIGHT, -.09), rack.origin + along * RACKED.x + Vector3.UP * RACKED.y + out * RACKED.z)
    pose = stand

func mine() -> bool:
    return not away and (state == HELD or state == SIDE or state == BAG)

## Into a chest, and out of it again.
func put_away() -> void:
    if hand >= 0:
        carry.holds[hand] = &""
        hand = -1
    state = BAG
    away = true

## To his right side, or into the book.
func hang(on: bool) -> void:
    if hand >= 0:
        carry.holds[hand] = &""
        hand = -1
    state = SIDE if on else BAG
    side = 1

func give_back() -> void:
    away = false

func held() -> bool:
    return state == HELD and not still

func _process(delta: float) -> void:
    delta = clampf(delta, .001, .05)
    rang += delta
    if still:
        if state == HELD and not carry.closed[hand] and carry.seen[hand]:
            combat.noise.play("grab", pose.origin, .5)
            carry.holds[hand] = &""
            hand = -1
            state = BAG
        if state == HELD:
            pose = _in_hand(hand)
        _show()
        return
    _hands()
    if state == HELD:
        gives += (-given * 210. - gives * 21.) * delta
        given = (given + gives * delta).limit_length(.17)
        var to := _in_hand(hand)
        speed = speed.lerp((to.origin - pose.origin + given) / delta, 1. - exp(-delta * 25.)) if to.origin.distance_to(pose.origin) < .6 else Vector3.ZERO
        pose = to.translated(given)
        _teeth()
    _show()

func _in_hand(i: int) -> Transform3D:
    var aim: Basis = (carry.controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).orthonormalized()
    return Transform3D(aim, carry.at(i) - aim * HANDLE)

func _hands() -> void:
    if state == HELD:
        if not carry.closed[hand] and carry.seen[hand]:
            _let_go()
        return
    if state == BAG:
        return
    for i in 2:
        if not carry.seen[i] or carry.holds[i] != &"":
            near[i] = false
            continue
        var can := false
        if state == SIDE:
            # A sword at the same hip hangs above it.
            var p: Vector3 = pose.affine_inverse() * carry.at(i)
            can = Vector2(p.x, p.y).length() < TAKES and absf(p.z) < .16 and not carry.reins[i] and (combat.state != combat.HIP or combat.hip != side or carry.at(i).y < pose.origin.y + .12)
        else:
            var p: Vector3 = (pose if state == STAND else fallen.global_transform).affine_inverse() * carry.at(i)
            can = Vector2(p.x, p.y).length() < WIDE + .05 and absf(p.z) < .20
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            _take(i)
            return

func _take(i: int) -> void:
    if fallen:
        fallen.queue_free()
        fallen = null
    state = HELD
    hand = i
    given = Vector3.ZERO
    gives = Vector3.ZERO
    carry.holds[i] = &"shield"
    combat.noise.play("grab", carry.at(i), 1.)
    carry.buzz(i, .35, .05)

func hand_over(i: int) -> void:
    if state != HELD:
        _take(i)
        pose = _in_hand(i)

func _let_go() -> void:
    var i := hand
    carry.holds[i] = &""
    hand = -1
    var hip: int = carry.at_hip(i)
    if hip >= 0:
        state = SIDE
        side = hip
        combat.noise.play("grab", pose.origin, .7)
        carry.buzz(i, .32, .04)
        return
    if pose.origin.distance_to(stand.origin) < .5:
        state = STAND
        pose = stand
        combat.noise.play("knock", pose.origin, .5)
        return
    state = LOOSE
    fallen = Loose.let_go(self, [[Vector3(.60, .30, .03), Vector3.ZERO], [Vector3(.30, .60, .03), Vector3.ZERO], [Vector3(.46, .46, .03), Vector3.ZERO], [.07, Vector3(0, 0, -.03)]], pose, speed, Vector3.ZERO, combat.noise)

func _show() -> void:
    body.visible = state != BAG
    match state:
        LOOSE:
            pose = fallen.global_transform
            # Left lying, it is hung up again.
            if fallen.forgotten(head.global_position):
                fallen.queue_free()
                fallen = null
                state = STAND
                pose = stand
        SIDE:
            # Flat against the thigh, its front outwards.
            var t: Transform3D = carry.trunk()
            var out := t.basis.x * (1. if side else -1.)
            var to: Vector3 = (out + t.basis.z * .30).normalized()
            pose = Transform3D(Basis(Vector3.UP.cross(-to), Vector3.UP, -to), carry._hip_spot(side) + out * .07 + t.basis.z * .10 + Vector3.DOWN * .10)
    body.global_transform = pose
    if state == BAG:
        return
    var light: Vector3 = world.light_at(pose.origin)
    paint.set_shader_parameter("shade", light if light.y > 0. else Vector3(1., 1., 0.))
    if state == HELD:
        combat.hold(hand, "sword", pose * Transform3D(Basis(Vector3.UP, PI / 2.), HANDLE))

# ------------------------------------------------------------------ what it stops

## How far in front of the board's middle its face is there: the boss stands out.
func _face(x: float, y: float) -> float:
    return -.014 - .072 * exp(-(x * x + y * y) / .0075)

## His blade against it, once in every small step. Whoever strikes is told how hard it was, and how fast it came to meet him.
func meet(foe: Node3D) -> void:
    var blade: RefCounted = foe.sword
    if blade.at.distance_squared_to(pose.origin) > 2.2:
        return
    var inside := pose.affine_inverse()
    var out := -pose.basis.z
    for k in 7:
        var y := .885 - .10 * k
        var p: Vector3 = blade.point(y)
        var q := inside * p
        if Vector2(q.x, q.y).length() > WIDE or q.z > .16:
            continue
        var deep := q.z - _face(q.x, q.y) + .012
        if deep <= 0.:
            continue
        var into: float = -(blade.speed_at(p) - speed).dot(out)
        if into > 0.:
            blade.push(p, out * into * 1.12 / blade.give(p, out))
        blade.shift(p, out * minf(deep, .06))
        if into > 1.6 and foe.to_strike():
            _struck(foe, p, into)
        return

func _struck(foe: Node3D, where: Vector3, into: float) -> void:
    var met := speed.dot(-pose.basis.z)
    var heavy: bool = foe.heavy
    var threw: bool = foe.shielded(met)
    var hard := clampf(into / 11., .3, 1.)
    combat.noise.play("clack", where, hard, .62)
    combat.noise.play("clang" if foe.harm > 0. else "knock", where, hard * .5, 1.2)
    if heavy:
        combat.noise.play("thump", where, 1., .6)
    carry.buzz(hand, clampf(hard * (1.4 if heavy else .8), .2, 1.), .22 if heavy else .08)
    var back := pose.basis.z
    gives += back * (4.2 if heavy else 2. * hard)
    if heavy:
        player.shove(Vector3(back.x, 0, back.z).normalized() * 2.6)
    rang = 0.
    combat.met.emit("thrown" if threw else ("heavy on shield" if heavy else "shield"), into)

## A beast's teeth stop at it too.
func _teeth() -> void:
    for b: Node3D in get_tree().get_nodes_in_group(&"beast"):
        if not b.settled or not b.has_method("spoil") or not b.alive() or b.global_position.distance_squared_to(pose.origin) > 6.:
            continue
        var part: Array = b.body()[0]
        var q: Vector3 = pose.affine_inverse() * part[2]
        if Vector2(q.x, q.y).length() < WIDE and q.z > -.17 and q.z < .10:
            if b.biting():
                combat.noise.play("clack", pose.origin, .9, .6)
                carry.buzz(hand, .9, .12)
                gives += pose.basis.z * 2.6
                b.spoil(4.)
