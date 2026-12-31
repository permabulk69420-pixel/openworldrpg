extends Node3D
## The camp across the lake: three men, one of them with a bow, their fire, and what lies about. Sees who comes, passes on the alarm, and lets them
## come at one in turn.

const Bandit := preload("bandit.gd")
const Archer := preload("archer.gd")
const BOWS := ["bandit_c"] # who has one
const Fire := preload("res://world/fire.gd")
const Torch := preload("res://things/torch.gd")
const LEASH := 48. # how far from the fire they go after somebody,
const LEASH_RIDER := 95. # and after somebody who is off with a horse of theirs
const ROUSED := 1.1 # seconds until they are after him
const DOZE := [22.3, 4.7] # between these hours only the one who walks is awake
const PURSE := Vector2i(4, 9)
const DAYS := 3 # until others have taken their place
const HEARS := Vector2(2.4, 11.) # how far off, somebody who stands still and somebody who runs
const HEARS_LOW := .35 # of that, if he keeps low
const CRIES := 5.5 # who falls without a word is still heard falling this near
# East and south of the fire: who, where, which way he looks, and what he does.
const MEN := [["bandit_a", Vector2(-.15, 2.28), PI, "sit"], ["bandit_b", Vector2(-2.42, -.62), 1.45, "sit"], ["bandit_c", Vector2(-8.5, 3.5), -1.4, "walk"]]
const BEAT := [Vector2(-8.5, 3.5), Vector2(-9., -5.), Vector2(-3., -10.5)]
# What stands in the way, and how wide it is.
const Coffer := preload("res://world/coffer.gd")
const CHEST := [Vector2(6.3, 1.9), -1.86, Vector3(-.45, 0, -.14), .12] # where the loot lies and how it is turned, and the chest in that
const KEEPER := "bandit_a" # has the key to it
const ROUND := [[Vector2.ZERO, 1.05], [Vector2(0, 2.45), .85], [Vector2(-2.7, -.6), .85], [Vector2(5.6, -3.6), 1.9], [Vector2(-4.9, -6.3), 1.7], [Vector2(6.3, 1.9), 1.15], [Vector2(-6.4, 3.6), .8], [Vector2(1.5, -7.), 1.1]]

@export var world: Node3D
@export var head: Node3D
@export var day: Node3D
@export var combat: Node3D
@export var things: Node3D
@export var wild: Node3D
@export var book: Node3D
@export var life: Node3D

var crew: Array = MEN
var around: Array = ROUND
var purse := PURSE
var days := DAYS
var patience := 0. # how long whoever is near already has to go away again
var men: Array[Node3D] = []
var turn: Node3D # whose it is to strike
var turn_for := 0.
var warned := 0. # seconds since they first said something
var calm := 0.
var doubts := {} # how sure each of them is that there is somebody
var laid := false
var leash := LEASH
var rouses := 0. # they have been called, and are getting to their feet
var coffer: Node3D
var clock := 0.
var dark := 0. # 1 at night
var fire: Node3D
var blood: Node3D:
    get: return wild.blood
var noise: Node3D:
    get: return combat.noise

func _ready() -> void:
    add_to_group(&"foes")
    add_to_group(&"wild") # a noise reaches them too
    if not world.is_node_ready():
        await world.ready
    var at := _lies()
    if at == Vector3.ZERO or not ResourceLoader.exists("res://people/bandit_a.glb"):
        return
    global_position = at
    _build()
    for m: Array in crew:
        var b: Bandit = (Archer if m[0] in BOWS else Bandit).new()
        b.camp = self
        add_child(b)
        b.place = spot(m[1])
        b.place_way = m[2]
        b.does = m[3]
        b.global_position = b.place
        b.rotation.y = m[2]
        b.setup(m[0], world, head)
        b.swung.connect(func() -> void: noise.play("swish", b.sword.point(.6), .9, 1.05))
        men.append(b)
        if m[0] == KEEPER:
            b.keeps_key()
    walks(BEAT)

## Where the one on watch goes up and down.
func walks(way_: Array) -> void:
    for m in men:
        if m.does == "walk":
            m.beat = PackedVector3Array(way_.map(func(p: Vector2) -> Vector3: return spot(p)))
            m.next = 0

## Whoever fell here before has been replaced.
func anew() -> void:
    for m in men:
        if not m.alive():
            m.again()

func dozes(m: Node3D) -> bool:
    return m.does == "sit" and m.mood == m.CALM and (world.hour > DOZE[0] or world.hour < DOZE[1])

## Somebody is on the back of a horse that is theirs, more or less.
func robbed() -> void:
    leash = LEASH_RIDER
    var up := living()
    if up.is_empty() or up.any(func(m: Node3D) -> bool: return m.mood in [m.CHASE, m.FIGHT]):
        return
    up.sort_custom(func(a: Node3D, b: Node3D) -> bool: return int(dozes(a)) * 100. + a.away < int(dozes(b)) * 100. + b.away)
    _speak(up[0], 3)
    warned = 0.
    calm = 0.
    rouses = ROUSED
    for m: Node3D in up:
        m.feel(m.WARN)

func _lies() -> Vector3:
    return world.far.get_meta("camp", Vector3.ZERO)

func _build() -> void:
    fire = Fire.new()
    fire.wide = Vector2(.27, .25)
    fire.tall = .42
    fire.tongues = 8
    fire.sparks = 12
    fire.leads = false
    fire.loud = 3.
    add_child(fire)
    fire.position.y = .10

## Which way their fire is from somebody, as long as it is bright there.
func glow_on(p: Vector3) -> Vector3:
    var to := fire.global_position + Vector3.UP * .35 - p
    var off := to.length()
    return to / maxf(off, .1) * lerpf(.12, 2.5, dark) / (1. + pow(off / 2.4, 2.)) if off < 14. else Vector3.ZERO

func spot(p: Vector2) -> Vector3:
    return global_position + Vector3(p.x, 0, p.y)

func living() -> Array:
    return men.filter(func(m: Node3D) -> bool: return m.alive())

func _process(delta: float) -> void:
    clock += delta
    dark = smoothstep(19., 21., world.hour) if world.hour > 12. else 1. - smoothstep(4.8, 6.6, world.hour)
    if men.is_empty():
        return
    var far := head.global_position.distance_to(global_position)
    if far > 140.:
        for m in men:
            if not m.alive() and day.days >= m.died + days:
                m.again()
        return
    if not laid and not is_nan(world.height_at(global_position.x, global_position.z)):
        _lay()
    turn_for -= delta
    _key()
    _purses()
    var up := living()
    if up.is_empty():
        return
    var hot: bool = up.any(func(m: Node3D) -> bool: return m.mood in [m.CHASE, m.FIGHT])
    if hot:
        if turn == null or not turn.alive() or turn_for < 0. and not turn.busy_with_it():
            _next(up)
        var lost: bool = far > leash or life.down
        calm = calm + delta if lost else 0.
        if calm > 1.5:
            _stand_down(up)
        return
    var wary: bool = up.any(func(m: Node3D) -> bool: return m.mood == m.WARN)
    if wary and rouses > 0.:
        rouses -= delta
        if rouses <= 0.:
            _attack(up)
        return
    if wary:
        warned += delta
        var near: float = up.map(func(m: Node3D) -> float: return m.away).min()
        if near < 6.5 and warned > patience or warned > 10. and near < 14.:
            _attack(up)
        elif near > 24.:
            calm += delta
            if calm > 2.:
                _stand_down(up)
        else:
            calm = 0.
        return
    for m in up:
        if m.mood != m.RUN and m.settled and _notices(m, delta):
            _warn(up, m)
            return

## He sees what is in front of him, less of it at night, unless it carries a torch, and less if it keeps low. Behind his back
## he only has his ears: somebody who runs is heard from far, and somebody who creeps from hardly any distance at all.
func _sees(m: Node3D) -> bool:
    if m.away > 30. or life.down:
        return false
    var low: bool = life.player.is_low()
    var asleep := dozes(m)
    if m.away < lerpf(HEARS.x, HEARS.y, wild.rush) * (HEARS_LOW if low else 1.) * (.6 if asleep else 1.):
        return true
    if asleep:
        return false
    var to: Vector3 = head.global_position - (m.global_position + Vector3.UP * 1.5)
    var far := 18. * smoothstep(.05, .6, to.normalized().dot(m.global_basis.z)) * lerpf(.78, 1.2, wild.rush) * (.6 if low else 1.)
    if world.hour < 5.5 or world.hour > 20.5:
        # Whoever stands by a torch is seen nearly as well as by day.
        var by := head.global_position.distance_to(Vector3(Torch.light.x, Torch.light.y, Torch.light.z)) if Torch.light.w > .3 else INF
        far *= 1.5 if things.held(0, &"torch") or things.held(1, &"torch") else lerpf(.95, .55, smoothstep(3.5, 7., by))
    if m.away > far:
        return false
    var ray := PhysicsRayQueryParameters3D.create(m.global_position + Vector3.UP * 1.5, head.global_position, 1)
    ray.exclude = combat.bodies()
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    return hit.is_empty() or hit.collider is CharacterBody3D

## It takes him a moment to be sure, and less the nearer it is.
func _notices(m: Node3D, delta: float) -> bool:
    var sure: float = doubts.get(m, 0.)
    sure = sure + delta * lerpf(5., 1.1, clampf(m.away / 16., 0., 1.)) if _sees(m) else maxf(0., sure - delta * .5)
    doubts[m] = 0. if sure >= 1. else sure
    return sure >= 1.

func _warn(up: Array, who: Node3D) -> void:
    warned = 0.
    calm = 0.
    for m: Node3D in up:
        m.feel(m.WARN)
    _speak(who, 0)

func _attack(up: Array) -> void:
    calm = 0.
    for m: Node3D in up:
        m.feel(m.CHASE)
    _speak(up.pick_random(), 1)
    _next(up)

func _stand_down(up: Array) -> void:
    leash = LEASH
    calm = 0.
    warned = 0.
    if not life.down:
        _speak(up.pick_random(), 2)
    for m: Node3D in up:
        m.life = minf(m.style.get("life", 1.), m.life + .35)
        m.worn = 0.
        m.feel(m.HOME)

func _speak(who: Node3D, which: int) -> void:
    who.say(which)

## Somebody has been hit.
func alarm(_who: Node3D) -> void:
    var up := living().filter(func(m: Node3D) -> bool: return m.mood not in [m.CHASE, m.FIGHT, m.RUN])
    if up:
        _attack(up)

## Something came down here with a noise.
func startle(where: Vector3, reach: float) -> void:
    if living().any(func(m: Node3D) -> bool: return m.global_position.distance_to(where) < reach) and living().all(func(m: Node3D) -> bool: return m.mood in [m.CALM, m.HOME]):
        _warn(living(), living().pick_random())

## Has one of them noticed you?
func astir() -> bool:
    return head.global_position.distance_to(global_position) < 70. and men.any(func(m: Node3D) -> bool: return m.alive() and not m.unaware())

## The player is down, and they go back to their fire.
func forget() -> void:
    leash = LEASH
    rouses = 0.
    for m: Node3D in living():
        m.feel(m.HOME)
        m.feel(m.CALM)
        m.life = m.style.get("life", 1.)
        m.worn = 0.
        m.global_position = m.place
        m.rotation.y = m.place_way
    calm = 0.

func gone(who: Node3D) -> void:
    if turn == who:
        turn = null
    if who.quietly and not living().any(func(m: Node3D) -> bool: return m.global_position.distance_to(who.global_position) < CRIES or _looks_at(m, who)):
        return
    alarm(who)

## Does he have somebody else in front of his eyes?
func _looks_at(m: Node3D, who: Node3D) -> bool:
    var to: Vector3 = who.global_position - m.global_position
    return to.length() < (16. if world.hour > 5.5 and world.hour < 20.5 else 9.) and to.normalized().dot(m.global_basis.z) > .35

# ------------------------------------------------------------------ in turn

func _next(up: Array) -> void:
    var others := up.filter(func(m: Node3D) -> bool: return m != turn and m.mood == m.FIGHT and not m.far_off())
    if others.is_empty():
        others = up.filter(func(m: Node3D) -> bool: return not m.far_off())
    if others.is_empty():
        others = up
    turn = others.pick_random()
    turn_for = randf_range(2.6, 5.)

## Is it his? The one whose turn it is loses it if he is too far away to use it.
func may(who: Node3D, _really := true) -> bool:
    if turn == null or turn != who and turn.mood != turn.FIGHT:
        turn = who
        turn_for = randf_range(2.6, 5.)
    return turn == who

## They do not stand in each other's way.
func apart(who: Node3D) -> Vector3:
    var push := Vector3.ZERO
    for m in men:
        if m != who and m.alive():
            var d: Vector3 = who.global_position - m.global_position
            d.y = 0.
            var far := d.length()
            if far < 2.2 and far > .01:
                push += d / far * (2.2 - far) / 1.2
    return push.limit_length(1.4)

## Which way to go to get there, round what is in the way.
func way(who: Node3D, to: Vector3) -> Vector3:
    var from: Vector3 = who.global_position
    var d := to - from
    d.y = 0.
    var far := d.length()
    d = d.normalized()
    var push := apart(who) * .6
    for o: Array in around:
        var c := spot(o[0])
        var off := c - from
        off.y = 0.
        var on := off.dot(d)
        if on < 0. or on > minf(far, 5.):
            continue
        var side := d * on - off
        var need: float = o[1] + .45
        if side.length() < need:
            push += (side.normalized() if side.length() > .05 else d.cross(Vector3.UP)) * (need - side.length()) * 1.3
    # And trees: feel for them.
    if Engine.get_process_frames() % 3 == who.get_index() % 3 or not who.has_meta("turn"):
        var ray := PhysicsRayQueryParameters3D.create(from + Vector3.UP * .8, from + Vector3.UP * .8 + d * minf(far, 2.6), 1)
        ray.exclude = combat.bodies()
        var hit := get_world_3d().direct_space_state.intersect_ray(ray)
        var turn_ := Vector3.ZERO
        if not hit.is_empty() and not hit.collider is CharacterBody3D and hit.normal.y < .6:
            turn_ = d.cross(Vector3.UP) * (1.2 if hit.normal.dot(d.cross(Vector3.UP)) >= 0. else -1.2)
        who.set_meta("turn", turn_)
    push += who.get_meta("turn")
    return (d + push).normalized()

## Out of the tents, the fire and the water.
func clear_of(who: Node3D, p: Vector3) -> Vector3:
    for o: Array in around:
        # Whoever sits on a log may.
        if who.mood == who.CALM:
            break
        var d := p - spot(o[0])
        d.y = 0.
        var need: float = o[1] + .22
        if d.length() < need and Vector2(who.place.x - p.x, who.place.z - p.z).length() > .8:
            p += (d.normalized() if d.length() > .01 else Vector3.RIGHT) * (need - d.length())
    if world.wet(p.x, p.z) and not world.wet(who.global_position.x, who.global_position.z):
        return who.global_position
    return p

# ------------------------------------------------------------------ what there is to take

## Something to eat stands by the fire.
func _lay() -> void:
    laid = true
    coffer = Coffer.new(life.doors.locks, self, CHEST)
    add_child(coffer)
    for t: Array in [[&"loaf", Vector3(.62, .47, 2.42), .4], [&"sausage", Vector3(.38, .43, 2.50), 1.2], [&"ale", Vector3(-3.6, .05, .25), 0.], [&"bacon", Vector3(-2.68, .47, .02), 1.6]]:
        var at := global_position + t[1] as Vector3
        at.y = world.height_at(at.x, at.z) + t[1].y
        things.leave(t[0], Transform3D(Basis(Vector3.UP, t[2]) * (Basis(Vector3.RIGHT, PI / 2.) if t[0] != &"ale" else Basis.IDENTITY), at + Vector3.UP * (.04 if t[0] == &"ale" else 0.)), Vector3.ZERO)

func dropped(at: Transform3D, speed: Vector3) -> void:
    things.leave(&"messer", at, speed)

## The key can be taken from him when he is dead, and by a quiet hand while he dozes. Then it is in that hand.
func _key() -> void:
    for m in men:
        if not m.has_key() or m.away > 3. or not (dozes(m) or not m.alive() and m.fell > 2.):
            continue
        var it: Vector3 = m.key.get_child(0).global_position
        for i in 2:
            if combat.carry.just[i] and combat.carry.holds[i] == &"" and combat.carry.at(i).distance_to(it) < (.14 if m.alive() else .34):
                m.key.visible = false
                things.bag[&"key"] = things.bag.get(&"key", 0) + 1
                things.take(&"key", i)
                return

## Close a hand at the belt of one who is dead, and his money is yours.
func _purses() -> void:
    for m in men:
        if m.alive() or m.robbed or m.fell < 2. or m.away > 3.:
            continue
        var belt: Vector3 = (m.skeleton.global_transform * m.skeleton.get_bone_global_pose(m.skeleton.find_bone("pelvis"))).origin
        for i in 2:
            if combat.carry.just[i] and combat.carry.at(i).distance_to(belt) < .34:
                m.robbed = true
                book.coins += randi_range(purse.x, purse.y)
                book.chink()
                combat.carry.buzz(i, .5, .08)
                return
