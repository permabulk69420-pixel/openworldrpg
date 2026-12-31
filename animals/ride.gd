extends CharacterBody3D
## Riding. Hold a hand on the saddle and close it, and you are up. The reins are in front of you: close a hand on them.
## Shake them, both hands down and up again, and he goes one pace faster: walk, trot, canter, gallop. Tug them back, both
## together, and he goes one pace slower, keep them there and he stops. Wherever else the hands are he keeps the pace he has. Draw one of
## them back and he turns that way, and so he does if both go to one side.
## The left stick turns him as well, with or without the reins. Let go of them and he keeps his pace, so that both hands are
## free for a bow. Standing or at a walk, the button for jumping gets you off.
## After the riding that was made with the horse, on the `horse` branch.
## What moves is this body, a round one lying along the ground. The horse and the rider are put where it has got to.

const GRIPS := preload("res://player/hands/grips.gd").GRIPS
const SADDLE := AABB(Vector3(-.48, 1.08, -.38), Vector3(.96, .80, .86)) # about it, on a horse that looks along -z
const EYE := 2.34 # the eyes above the ground
const SADDLE_AT := Vector3(0, 1.56, .05)
const NECK := .08 # and the neck behind that
const SIDEWAYS := .4 # how much of a slope to one side he takes with him. The rest is in his legs
const GAITS := [0., 1.52, 3.16, 5.08, 8.45] # metres a second, as the clips were made: on a loose rein he falls into one
const TIP := .12 # what is watched is a point so far before the hand, so that a flick of the wrist will do
const SHAKE := .8 # metres a second downwards. Slower than this is no shake,
const DEEP := .045 # and neither is less than this
const TOGETHER := .22 # seconds that one hand may be later than the other
const AGAIN := .5 # seconds until the next one counts
const TUG := .7 # metres a second backwards. Slower than this is no tug, only hands that go somewhere,
const LONG := .11 # and neither is less than this in one go
const ALIKE := .65 # both do the same in a tug. Where one does less than this of what the other does, it is a turn
const GIVES := .05 # as far forward again and the tug is over
const APART := .10 # and so it is if one goes on by itself
const STILL := .9 # seconds held back until he stops altogether
const SETTLES := .5 # and until a hand that has just taken the rein is where it wants to be
const SLOWER := 7.
const TURN := 1.25 # radians a second where he stands. The faster he is the wider he turns
const BEND := [.05, .24] # by so much one hand has to be behind the other
const PULL := 16.
const REINS := AABB(Vector3(-.44, -1., -.85), Vector3(.88, .76, .81)) # where they can be taken hold of, seen from the neck: right up to the belly
const BELT := Vector2(.21, .24) # but further out than this and not so far ahead, a hand may be after what hangs on the belt
const STIRRUP := Vector3(.41, .80, -.05) # the sole of the foot
const BESIDE := .98 # where one gets off
const SLACK := .30 # metres that one may wander about on the floor at home before the saddle comes along
const FELT := [.0, .05, .09, .13, .16] # how much of each hoof is felt in the hands, by the gait

@export var world: Node3D
@export var player: CharacterBody3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var doors: Node3D
@export var life: Node3D
@export var body: Node3D
@export var horses: Node3D

var horse: Node3D # the one that you are on
var speed := 0.
var goal := 0.
var bend := 0. # radians a second, to the left
var high := 0. # the ground beneath him, smoothed
var lean := 0.
var bank := 0.
var rides := Vector2.ZERO # the same two, slower: the rider goes along with the hills but not with every bump
var turned := 0. # from the way you look to the way he does, in your room
var middle := Vector3.ZERO # where your neck was in it when you got up, and how high your eyes are
var clock := 0.
var since: Array[float] = [0., 0.] # how long each hand has had its rein,
var was: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # where it was a moment ago,
var fast: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # how it moves,
var sunk: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO] # how far down and back it has come in one go,
var most: Array[float] = [0., 0.] # the fastest it was in that, and
var shaken: Array[float] = [-1., -1.] # when it was last shaken
var hand: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # the hand itself, a moment ago,
var goes: Array[float] = [0., 0.] # how fast it goes back,
var run: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # how far it has come in one go, and
var hard: Array[float] = [0., 0.] # the fastest it was in that
var tugged: Array[float] = [-1., -1.] # when it was last tugged,
var length: Array[float] = [0., 0.] # how far, and
var far: Array[float] = [0., 0.] # the furthest back it has been since
var ready_at := 0. # for another shake
var drawn := 0. # how long both have been held back. 0 if they are not
var near: Array[bool] = [false, false]
var close: Node3D # one whose saddle a hand is at
var gait := 0

func _ready() -> void:
    process_priority = 14 # after all that can be in a hand
    collision_layer = 0
    collision_mask = 9 # houses, trees and people, and what only stops people
    floor_constant_speed = true
    floor_snap_length = .38
    floor_max_angle = .70
    var shape := CollisionShape3D.new()
    var round_ := CapsuleShape3D.new()
    round_.radius = .385
    round_.height = 1.79
    shape.shape = round_
    shape.position = Vector3(0, .415, -.045)
    shape.rotation.x = PI / 2.
    add_child(shape)
    add_collision_exception_with(player)
    set_physics_process(false)
    life.fell.connect(_fell)
    player.right.button_pressed.connect(_pressed)

## Him, seen the way he looks: -z is ahead and x is to the right.
func _frame() -> Transform3D:
    return Transform3D(Basis(Vector3.UP, rotation.y + PI), Vector3(global_position.x, high, global_position.z))

func _process(delta: float) -> void:
    if horse:
        # The hips stay with him, whichever way you look.
        carry.yaw = -turned
        _reins()
        if not doors.busy:
            _feel(delta)
        body.astride = [_foot(-1.), _foot(1.)]
    elif not doors.busy and not doors.room and player.is_physics_processing():
        _look()

# ------------------------------------------------------------------ up and down

func _look() -> void:
    close = null
    for h: Node3D in horses.get_children():
        if h.saddled and not h.tied and h.settled and h.away < 4.:
            close = h
    for i in 2:
        var can: bool = close != null and carry.seen[i] and carry.holds[i] == &"" and _at_saddle(close, carry.at(i))
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            carry.buzz(i, .4, .05)
            _up(close)
            return

func _at_saddle(h: Node3D, hand: Vector3) -> bool:
    var from := Transform3D(Basis(Vector3.UP, h.global_rotation.y + PI), h.global_position)
    return SADDLE.has_point(from.affine_inverse() * hand / h.big)

func _up(h: Node3D) -> void:
    doors.busy = true
    combat.noise.play("grab", h.global_position + Vector3.UP * 1.5, 1.)
    await doors.fade(1.)
    player.set_physics_process(false)
    player.velocity = Vector3.ZERO
    player.travel = Vector3.ZERO
    player.stand_up()
    horse = h
    horse.mounted(true)
    horse.add_to_group(&"ridden")
    add_collision_exception_with(horse.solid)
    doors.riding = true
    high = horse.global_position.y
    global_position = horse.global_position + Vector3.UP * .03
    rotation.y = horse.global_rotation.y
    velocity = Vector3.ZERO
    speed = 0.
    goal = 0.
    bend = 0.
    lean = -horse.lean
    bank = 0.
    rides = Vector2(lean, 0.)
    # What he looks at now is straight ahead from here on.
    var look: Vector3 = player.global_basis.inverse() * -head.global_basis.z
    if Vector2(look.x, look.z).length() < .35:
        look = player.global_basis.inverse() * head.global_basis.y * (1. if look.y < 0. else -1.)
    turned = -atan2(-look.x, -look.z)
    middle = _neck()
    middle.y = maxf(player.to_local(head.global_position).y, body.tall)
    _seat()
    combat.felt.clear()
    set_physics_process(true)
    for i in 2:
        if carry.closed[i] and carry.seen[i] and carry.holds[i] == &"":
            _take(i)
    await get_tree().process_frame
    await doors.fade(0.)
    doors.busy = false

## Where the neck is, in the space that the player walks round in.
func _neck() -> Vector3:
    return player.to_local(head.global_transform * Vector3(0, -.09, .09))

static func _tilt(by: Vector2) -> Basis:
    return Basis(Vector3.BACK, by.y) * Basis(Vector3.RIGHT, by.x)

func _seat() -> void:
    var f := _frame()
    var level := f.basis * Basis(Vector3.UP, turned)
    var at: Vector3 = f * (_tilt(rides) * SADDLE_AT * horse.big + Vector3(0, 0, NECK))
    at.y += (EYE - SADDLE_AT.y) * horse.big - middle.y
    player.global_transform = Transform3D(level, at - level * Vector3(middle.x, 0, middle.z))

## On the side where there is room, the left if both have it.
func _off() -> void:
    var f := _frame()
    var space := get_world_3d().direct_space_state
    for side: float in [-1., 1.]:
        var at := f * Vector3(side * BESIDE, 0, .03)
        var y := _ground(at)
        if is_nan(y) or absf(y - high) > .60:
            continue
        at.y = y + .05
        var capsule: CollisionShape3D = player.get_node("Capsule")
        var q := PhysicsShapeQueryParameters3D.new()
        q.shape = capsule.shape
        q.transform = Transform3D(Basis.IDENTITY, at) * capsule.transform
        q.collision_mask = player.collision_mask
        q.exclude = [player.get_rid(), get_rid(), horse.solid.get_rid()]
        if not space.intersect_shape(q, 1).is_empty():
            continue
        doors.busy = true
        await doors.fade(1.)
        if not horse:
            return
        _leave()
        doors._stand(at, -f.basis.z)
        player.set_physics_process(true)
        combat.noise.play("grab", at + Vector3.UP, .6)
        await get_tree().process_frame
        await doors.fade(0.)
        doors.busy = false
        return
    # No room to get down.
    _no()

func _no() -> void:
    for i in 2:
        carry.buzz(i, .5, .08)

func _pressed(button: StringName) -> void:
    if button != &"ax_button" or not horse or doors.busy or get_tree().paused:
        return
    if speed > GAITS[1] + .3:
        _no()
    else:
        _off()

func _leave() -> void:
    for i in 2:
        if carry.holds[i] == &"rein":
            carry.holds[i] = &""
        horse.held[i] = null
        carry.reins[i] = false
    remove_collision_exception_with(horse.solid)
    horse.mounted(false)
    horse.remove_from_group(&"ridden")
    horse = null
    body.astride = []
    doors.riding = false
    set_physics_process(false)

## Knocked out of the saddle. He finds his own way home.
func _fell() -> void:
    if not horse:
        return
    var h := horse
    _leave()
    await get_tree().create_timer(1.2).timeout
    h.home()

# ------------------------------------------------------------------ the reins

func _take(i: int) -> void:
    carry.holds[i] = &"rein"
    horse.held[i] = carry.controllers[i]
    since[i] = 0.
    was[i] = Vector3.INF
    shaken[i] = -1.
    tugged[i] = -1.
    drawn = 0.
    combat.noise.play("grab", carry.at(i), .6)
    carry.buzz(i, .3, .04)

func _reins() -> void:
    for i in 2:
        if carry.holds[i] == &"rein":
            if not carry.closed[i] and carry.seen[i]:
                carry.holds[i] = &""
                horse.held[i] = null
                continue
            hands.grasp[i] = GRIPS["left" if i == 0 else "right"].bunch.bends
            continue
        var p := _from_neck(i)
        var there := REINS.has_point(p) and (absf(p.x) < BELT.x or -p.z > .15)
        # The sword and the shield look for a hand before this does, and leave it alone here.
        carry.reins[i] = REINS.has_point(p) and (absf(p.x) < BELT.x or -p.z > BELT.y)
        var can: bool = not doors.busy and carry.seen[i] and carry.holds[i] == &"" and there
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            _take(i)

func _from_neck(i: int) -> Vector3:
    return _frame().basis.inverse() * (carry.at(i) - head.global_transform * Vector3(0, -.09, .09))

static func _part(from: float, to: float, x: float) -> float:
    return clampf((x - from) / (to - from), 0., 1.)

func _held() -> Array[int]:
    var held: Array[int] = []
    for i in 2:
        if carry.holds[i] == &"rein":
            held.append(i)
    return held

## What the hands tell him. Where they are in the room counts, not where they are from the head: that nods and leans.
func _feel(delta: float) -> void:
    clock += delta
    var held := _held()
    if held.is_empty() or delta <= 0.:
        drawn = 0.
        return
    var room := Basis(Vector3.UP, turned)
    for i in held:
        var ahead: Vector3 = -(carry.controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
        var now := room * player.to_local(carry.at(i) + ahead * TIP)
        var at := room * player.to_local(carry.at(i))
        if was[i] == Vector3.INF:
            was[i] = now
            fast[i] = Vector3.ZERO
            hand[i] = at
            goes[i] = 0.
            run[i] = Vector3.ZERO
        since[i] += delta
        fast[i] = fast[i].lerp((now - was[i]) / delta, .5)
        if fast[i].y < -.2:
            sunk[i] += Vector2(was[i].y - now.y, maxf(now.z - was[i].z, 0.))
            most[i] = maxf(most[i], -fast[i].y)
        else:
            sunk[i] = Vector2.ZERO
            most[i] = 0.
        was[i] = now
        if most[i] > SHAKE and sunk[i].x > DEEP and sunk[i].y < sunk[i].x:
            shaken[i] = clock
        # A tug goes back, and not up, down or to one side.
        goes[i] = lerpf(goes[i], (at.z - hand[i].z) / delta, .5)
        if goes[i] > .2:
            run[i] += at - hand[i]
            hard[i] = maxf(hard[i], goes[i])
        else:
            run[i] = Vector3.ZERO
            hard[i] = 0.
        hand[i] = at
        if since[i] > SETTLES and hard[i] > TUG and run[i].z > LONG and Vector2(run[i].x, run[i].y).length() < run[i].z * .7:
            tugged[i] = clock
            length[i] = run[i].z
            far[i] = at.z
    if held.all(func(i: int) -> bool: return shaken[i] >= 0. and clock - shaken[i] < TOGETHER) and clock > ready_at:
        ready_at = clock + AGAIN
        drawn = 0.
        for i in held:
            shaken[i] = -1.
            tugged[i] = -1.
            carry.buzz(i, .7, .05)
        combat.noise.play("swish", horse.global_position + Vector3.UP * 1.5, .5, 1.35)
        combat.noise.play("grab", horse.global_position + Vector3.UP * 1.5, .5, 1.2)
        _pace(1)
    elif drawn <= 0.:
        # Where one has gone forward again while the other comes back, they are going over to the other side.
        if clock > ready_at and held.all(func(i: int) -> bool: return tugged[i] >= 0. and clock - tugged[i] < TOGETHER and hand[i].z > far[i] - GIVES) \
                and (held.size() < 2 or minf(length[0], length[1]) > maxf(length[0], length[1]) * ALIKE):
            ready_at = clock + AGAIN * .6
            drawn = delta
            for i in held:
                tugged[i] = -1.
                far[i] = hand[i].z
                length[i] = hand[i].z
                carry.buzz(i, .4, .05)
            _pace(-1)
    else:
        drawn += delta
        for i in held:
            far[i] = maxf(far[i], hand[i].z)
        if held.any(func(i: int) -> bool: return hand[i].z < far[i] - GIVES) \
                or (held.size() == 2 and absf((hand[0].z - length[0]) - (hand[1].z - length[1])) > APART):
            drawn = 0.
        elif drawn > STILL:
            goal = 0.

## One faster, or one slower.
func _pace(by: int) -> void:
    if by > 0:
        for g: float in GAITS:
            if g > goal + .35:
                goal = g
                return
    else:
        for k in range(GAITS.size() - 1, -1, -1):
            if GAITS[k] < goal - .35:
                goal = GAITS[k]
                return
        goal = 0.

func _ask(delta: float) -> float:
    var held := _held()
    var turn := 0.
    for i in held:
        var p := _from_neck(i)
        if held.size() == 2:
            turn += -p.z * (-1. if i == 0 else 1.) - p.x * .5
        else:
            turn -= p.x - (-.13 if i == 0 else .13)
    # He has been going slower by himself, or something was in the way: he falls into the pace nearest to that.
    var best := 0.
    for g: float in GAITS:
        if absf(g - goal) < absf(best - goal):
            best = g
    goal = move_toward(goal, best, delta * .9)
    var side: float = player.stick(player.left.get_vector2("primary")).x
    return clampf(signf(turn) * pow(_part(BEND[0], BEND[1], absf(turn)), 1.3) - signf(side) * pow(absf(side), 1.5), -1., 1.)

# ------------------------------------------------------------------ over the land

func _physics_process(delta: float) -> void:
    var asks := 0.
    if not doors.busy:
        asks = _ask(delta)
    var ahead := global_basis.z
    # Where the land has not been loaded yet he does not go.
    if is_nan(world.height_at(global_position.x + ahead.x * 14., global_position.z + ahead.z * 14.)):
        goal = 0.
    speed = move_toward(speed, goal, delta * (3.6 if speed < goal else SLOWER))
    bend = lerpf(bend, asks * TURN / (1. + speed * .091), 1. - exp(-delta * 6.8))
    rotate_y(bend * delta)
    ahead = global_basis.z
    var fall := minf(velocity.y, 0.) - PULL * delta
    velocity = ahead * speed
    velocity.y = fall
    move_and_slide()
    var real := get_real_velocity()
    if is_on_wall():
        speed = minf(speed, Vector2(real.x, real.z).length())
        goal = minf(goal, speed + .4)
    _terrain(delta)
    horse.carried(Vector3(global_position.x, high, global_position.z), rotation.y, lean, bank, speed, bend)
    # Somebody who has walked off across his room takes the saddle along.
    var at := _neck()
    var off := Vector2(at.x - middle.x, at.z - middle.z)
    if off.length() > SLACK:
        off -= off.normalized() * SLACK
        middle += Vector3(off.x, 0, off.y)
    _seat()

func _ground(at: Vector3) -> float:
    var ray := PhysicsRayQueryParameters3D.create(Vector3(at.x, high + 1.2, at.z), Vector3(at.x, high - 1.6, at.z), 1, [get_rid(), player.get_rid(), horse.solid.get_rid()])
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    return NAN if hit.is_empty() or hit.normal.y < .7 else hit.position.y

func _terrain(delta: float) -> void:
    var f := Transform3D(Basis(Vector3.UP, rotation.y + PI), Vector3(global_position.x, 0, global_position.z))
    var front := _ground(f * Vector3(0, 0, -.54))
    var back := _ground(f * Vector3(0, 0, .72))
    var left := _ground(f * Vector3(-.24, 0, 0))
    var right := _ground(f * Vector3(.24, 0, 0))
    var y := global_position.y
    var up := 0.
    var side := 0.
    if not is_nan(front) and not is_nan(back):
        y = lerpf(front, back, .54 / 1.26)
        up = clampf(atan2(front - back, 1.26), -.6, .6)
    if not is_nan(left) and not is_nan(right):
        side = clampf(atan2(right - left, .48) * SIDEWAYS, -.12, .12)
    # Never far from what he really stands on.
    y = clampf(y, global_position.y - .48, global_position.y + .16)
    var ease := 1. - exp(-delta * 11.)
    lean = lerpf(lean, up, ease)
    bank = lerpf(bank, side + .013 * bend * speed, ease)
    high = lerpf(high, y, 1. - exp(-delta * 13.))
    rides = rides.lerp(Vector2(lean, bank), 1. - exp(-delta * 3.5))

func _foot(side: float) -> Transform3D:
    var f := _frame()
    return Transform3D(f.basis, f * (_tilt(Vector2(lean, bank)) * (STIRRUP * Vector3(side, 1, 1) * horse.big)))

## Called by him for every hoof that comes down.
func trod() -> void:
    var g := 0
    for k in GAITS.size():
        if speed > GAITS[k] * .8:
            g = k
    for i in 2:
        if carry.holds[i] == &"rein" and FELT[g] > 0.:
            carry.buzz(i, FELT[g], .018)
