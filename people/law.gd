extends Node3D
## What comes of hitting people. Whoever has been hit runs for a guard, unless one has seen it himself, and the guard comes and
## asks for a fine. One can pay, go to jail, or refuse, and then he draws his sword. Until it is settled the guards know you
## when they see you, and those you have hit will have nothing to do with you.
## To a guard this is what the camp is to the men in it: it knows the way, whose turn it is, and what to do when one is hit.

const Folk := preload("res://talk/folk.gd")
const Struck := preload("struck.gd")
const FINE := 10 # for a fist,
const ARMED := 25 # and for anything else. Twice as much for the second time in one day, and so on
const SEES := 26. # how far off a guard sees a blow
const KNOWS := 15. # and somebody who still owes him
const HELPS := 46. # and comes to help another guard
const LOSES := 62. # when he gives up
const PUNCH := 2.3 # metres a second. A closed hand slower than this is no blow
const FIST := .055
const AHEAD := .05 # from where the hand is held to the knuckles
const AGAIN := .55 # seconds until the same hand can land again
const MORNING := 7.
const CELLAR := "hill_cellar" # there they are paid for it
# Where one is let out in the morning, and which way one looks then.
const OUT := {"brodek": [Vector3(-64.5, 0, 411.5), Vector3(0, 0, -1)], "hill": [Vector3(71.8, 0, 1408.), Vector3(.1, 0, 1)]}

@export var world: Node3D
@export var people: Node3D
@export var player: CharacterBody3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var doors: Node3D
@export var day: Node3D
@export var wild: Node3D
@export var talk: Node3D
@export var life: Node3D
@export var book: Node3D

var known := false # a guard knows of it
var wronged := {} # whom you have hit, and what it costs
var times := 0 # how often it has been settled today
var on_day := -1
var active: Node3D # the guard who has come for you
var warned := 0
var lost := 0.
var next_look := 0.
var clock := 0.
var towns := {} # the ways through each of them
var tracks := {} # where everybody is going
var turn: Node3D
var turn_for := 0.
var was: Array = [Vector3.INF, Vector3.INF]
var speed: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var tired: Array[float] = [0., 0.]
var throats: Array[AudioStreamPlayer3D] = []
var cried := 0
var blood: Node3D:
    get: return wild.blood
var noise: Node3D:
    get: return combat.noise

func _ready() -> void:
    process_priority = 9 # before the blades
    for i in 2:
        var a := AudioStreamPlayer3D.new()
        a.unit_size = 5.
        a.max_distance = 60.
        add_child(a)
        throats.append(a)
    for town: String in OUT:
        var ways: Resource = load("res://people/ways_%s.res" % town)
        towns[town] = ways
        WorkerThreadPool.add_task(ways.ready_up)
    doors.went.connect(_went)
    people.child_entered_tree.connect(_knows)
    for p in people.get_children():
        _knows(p)

## Somebody new. The swordmaster hits back by himself.
func _knows(p: Node) -> void:
    if p.has_method("calm"):
        p.camp = self
    elif not p.has_method("fighting"):
        p.law = self
        p.add_to_group(&"folk")

func _went(where: String) -> void:
    talk_over()
    if where == "":
        if known and not life.down:
            _waits_outside()
    elif where != CELLAR:
        for p: Node3D in doors.room.seats:
            _knows(p)

# ------------------------------------------------------------------ what has been done

func settled() -> bool:
    return wronged.is_empty()

func fine() -> int:
    if on_day != day.days:
        times = 0
    var all := 0
    for kind: String in wronged:
        all += wronged[kind]
    return all << mini(times, 4)

## Will he have nothing to do with you?
func shuns(p: Node3D) -> bool:
    return wronged.has(p.kind)

## One of the town has been hit.
func struck(p: Node3D, where: String, way: Vector3, hard: float, edge: float, weapon: bool) -> void:
    wronged[p.kind] = maxi(wronged.get(p.kind, 0), ARMED if weapon else FINE)
    if talk.who == p:
        talk._leave()
    var w: Vector3 = p.global_basis.inverse() * way
    p.look.jolt(Vector3(w.z, w.x * .6, -w.x) * 420. * clampf(hard, .3, 1.2))
    if edge > .5:
        blood.drop(p.global_position + Vector3(way.x, 0, way.z) * randf_range(.1, .4), clampf(hard * .6, .2, .8))
    if p.scare == null:
        p.scare = Struck.new(p, self)
    p.scare.hit(way, ((.42 if edge > .5 else .24) * hard + .12) * {"head": 1.5, "arm": .6, "leg": .6}.get(where, 1.))
    if doors.room:
        known = true # somebody has gone for him
        return
    for g in guards():
        if g.calm() and _sees(g, p.global_position, SEES):
            told(g)

func cry(p: Node3D) -> void:
    cried += 1
    var a := throats[cried % 2]
    var spoken := Folk.voice(p.kind, Folk.HIT[0 if not known else 1])
    if ResourceLoader.exists(spoken):
        a.stream = load(spoken)
        a.global_position = p.global_position + Vector3.UP * 1.5
        a.play()

# ------------------------------------------------------------------ the guards

func guards() -> Array:
    return people.get_children().filter(func(p: Node) -> bool: return p.has_method("calm") and p.alive())

func nearest_guard(at: Vector3) -> Node3D:
    var best: Node3D
    var least := 220.
    for g: Node3D in guards():
        var far := Vector2(g.global_position.x - at.x, g.global_position.z - at.z).length()
        if far < least:
            least = far
            best = g
    return best

func _sees(g: Node3D, what: Vector3, far: float) -> bool:
    var from := g.global_position + Vector3.UP * 1.6
    if from.distance_to(what) > far:
        return false
    var ray := PhysicsRayQueryParameters3D.create(from, what + Vector3.UP * (1.3 if what != head.global_position else 0.), 1)
    ray.exclude = combat.bodies()
    var hit := get_world_3d().direct_space_state.intersect_ray(ray)
    return hit.is_empty() or hit.collider is CharacterBody3D

## A guard hears of it, or has seen it.
func told(g: Node3D) -> void:
    known = true
    if active == null or not active.alive() or active.calm():
        active = g
        warned = 0
        lost = 0.
        g.feel(g.COMES)

func _process(delta: float) -> void:
    clock += delta
    global_position = head.global_position # the ring of those who fight is wherever you are
    if doors.busy or life.down:
        return
    _fists(delta)
    if doors.room:
        return
    turn_for -= delta
    if active and (not is_instance_valid(active) or not active.is_inside_tree() or not active.alive() or active.calm()):
        active = null
    if active:
        lost = lost + delta if active.away > LOSES else 0.
        if lost > 2.:
            for g in guards():
                if not g.calm():
                    g.feel(g.HOME)
            talk_over()
            active = null
        return
    next_look -= delta
    if not known or next_look > 0.:
        return
    next_look = .4
    for g in guards():
        if g.settled and g.calm() and g.away < KNOWS and _sees(g, head.global_position, KNOWS):
            told(g)
            return

## He has come up to you.
func stops(g: Node3D) -> void:
    if g != active or doors.busy or talk.asleep:
        return
    g.feel(g.STOPS)
    talk.arrest(g, {"name": "Guard", "hello": [Folk.GUARD.stop.pick_random()], "clips": ["idle", "idle"], "arrest": true,
        "says": [["Here's your money. (%d)" % fine(), "fine"], ["Take me in, then.", "jail"], ["I'm not paying.", "refuse"]]})

func talk_over() -> void:
    if talk.who and talk.folk.has("arrest"):
        talk._leave()

## You have turned your back on him.
func walked_off(g: Node3D) -> void:
    if g != active or g.mood != g.STOPS:
        return
    warned += 1
    if warned > 1:
        refused(g)
        return
    g.shout(Folk.GUARD.walks)
    g.feel(g.COMES)

## Can it be paid?
func pays() -> bool:
    var all := fine()
    if book.coins < all:
        return false
    book.coins -= all
    book.chink()
    _settles()
    return true

func _settles() -> void:
    if on_day != day.days:
        times = 0
    on_day = day.days
    times += 1
    known = false
    wronged.clear()

## After the last word.
func goes(g: Node3D) -> void:
    if g.mood == g.STOPS:
        g.feel(g.HOME)
    active = null

func refused(g: Node3D) -> void:
    g.shout(Folk.GUARD.refused)
    _draws(g)

func _draws(g: Node3D) -> void:
    known = true
    active = g
    lost = 0.
    talk_over()
    for other in guards():
        if other == g or other.global_position.distance_to(g.global_position) < HELPS:
            other.minding = ""
            other.feel(other.CHASE)

## One of them has been hit.
func alarm(g: Node3D, weapon := true) -> void:
    wronged[g.kind] = maxi(wronged.get(g.kind, 0), ARMED if weapon else FINE)
    if g.mood not in [g.CHASE, g.FIGHT]:
        _draws(g)

# ------------------------------------------------------------------ jail

## Is it a guard who has brought you down?
func catches() -> bool:
    return active != null and is_instance_valid(active) and active.mood in [active.CHASE, active.FIGHT]

func jail() -> void:
    doors.busy = true
    talk_over()
    if doors.riding:
        life.fell.emit() # the horse goes home alone
    await doors.fade(1.)
    await get_tree().create_timer(1.6).timeout
    await out()
    life.wounds = 0.
    await doors.settle()
    await doors.fade(0.)
    doors.busy = false

## The next morning, in the street. There is no jail to be seen yet.
func out() -> void:
    _settles()
    for p: Node in people.get_children():
        if p.get("scare"):
            p.scare.over()
        elif p.has_method("calm") and not p.calm():
            p._as_before()
    active = null
    day.skip_to(MORNING)
    times = 0
    var town: String = _town(head.global_position)
    var at: Vector3 = OUT[town][0]
    var way_: Vector3 = OUT[town][1]
    player.set_physics_process(false)
    player.velocity = Vector3.ZERO
    var y: float = world.height_at(at.x, at.z)
    at.y = player.global_position.y if is_nan(y) else y
    doors._stand(at, way_)
    await get_tree().process_frame
    var waited := 0.
    while waited < 6. and (is_nan(world.height_at(at.x, at.z)) or not world.settled()):
        waited += get_process_delta_time()
        await get_tree().process_frame
    y = world.height_at(at.x, at.z)
    if not is_nan(y):
        at.y = y
    doors._stand(at, way_)
    player.set_physics_process(true)

## You come out of a house where you have hit somebody, and there he is.
func _waits_outside() -> void:
    var g := nearest_guard(head.global_position)
    if g == null:
        return
    var ahead := -head.global_basis.z
    ahead.y = 0.
    ahead = ahead.normalized()
    var at := head.global_position + ahead * 3.2
    var ways: Resource = _ways(at)
    if ways and ways.grid:
        at = ways._middle(ways.beside(at))
    var y: float = world.height_at(at.x, at.z)
    g.global_position = Vector3(at.x, y if not is_nan(y) else player.global_position.y, at.z)
    g.away = 3.
    active = null
    told(g)

# ------------------------------------------------------------------ what the camp is to its men

func glow_on(_p: Vector3) -> Vector3:
    return Vector3.ZERO

func may(who: Node3D, _really := true) -> bool:
    if turn == null or not is_instance_valid(turn) or turn != who and (turn.mood != turn.FIGHT or turn_for < 0. and not turn.busy_with_it()):
        turn = who
        turn_for = randf_range(2.6, 5.)
    return turn == who

func living() -> Array:
    return guards()

func gone(who: Node3D) -> void:
    if turn == who:
        turn = null
    if active == who:
        active = null
        for g in guards():
            if g.mood in [g.CHASE, g.FIGHT]:
                active = g

func dropped(_at: Transform3D, _speed: Vector3) -> void:
    pass

func apart(who: Node3D) -> Vector3:
    var push := Vector3.ZERO
    for p: Node3D in people.get_children():
        if p != who and p.visible:
            var d := who.global_position - p.global_position
            d.y = 0.
            var far := d.length()
            if far < 1.3 and far > .01:
                push += d / far * (1.3 - far) / .7
    return push.limit_length(1.2)

func _town(p: Vector3) -> String:
    return "hill" if p.z > 900. else "brodek"

func _ways(p: Vector3) -> Resource:
    var ways: Resource = towns[_town(p)]
    return ways if ways.has(p) else null

## Which way to go to get there, round the houses.
func way(who: Node3D, to: Vector3) -> Vector3:
    var from := who.global_position
    var ways := _ways(from)
    var next := Vector3(to.x, 0, to.z)
    if ways and ways.grid:
        var t: Dictionary = tracks.get(who, {})
        if t.is_empty() or clock - t.at > 3. or (t.to as Vector3).distance_to(to) > 1.5 and clock - t.at > .45:
            t = {"to": to, "at": clock, "way": ways.way(from, to)}
            tracks[who] = t
        var corners: PackedVector3Array = t.way
        while corners.size() > 1 and Vector2(corners[0].x - from.x, corners[0].z - from.z).length() < .7:
            corners.remove_at(0)
        t.way = corners
        if corners:
            next = corners[0]
    var d := Vector3(next.x - from.x, 0, next.z - from.z).normalized()
    return (d + apart(who) * .45).normalized()

## Not into a house.
func clear_of(who: Node3D, p: Vector3) -> Vector3:
    var ways := _ways(p)
    var from := who.global_position
    if ways == null or ways.clear(p) or not ways.clear(from):
        return p
    for q: Vector3 in [Vector3(p.x, p.y, from.z), Vector3(from.x, p.y, p.z)]:
        if ways.clear(q):
            return q
    return from

# ------------------------------------------------------------------ your fists

## An empty hand that is closed and moves fast enough.
func _fists(delta: float) -> void:
    var there: Array[Node3D] = []
    if not doors.riding and not (doors.room and doors.inside.room == CELLAR):
        for p: Node3D in get_tree().get_nodes_in_group(&"folk") + guards():
            if p.visible and p.settled and p.alive() and p.global_position.distance_squared_to(player.global_position) < 4.4:
                there.append(p)
    carry.beside = not there.is_empty()
    var stand := player.global_transform.affine_inverse()
    for i in 2:
        tired[i] -= delta
        var ahead: Vector3 = -(carry.controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
        var now: Vector3 = carry.at(i) + ahead * AHEAD
        var mine := stand * now
        var before: Vector3 = was[i]
        was[i] = mine
        if before == Vector3.INF or before.distance_to(mine) > .6:
            speed[i] = Vector3.ZERO
            continue
        speed[i] = speed[i].lerp(player.global_basis * ((mine - before) / maxf(delta, .001)), .6)
        if there.is_empty() or tired[i] > 0. or not carry.seen[i] or not carry.closed[i] or carry.holds[i] != &"" or speed[i].length() < PUNCH:
            continue
        var from := player.global_transform * before
        for p in there:
            if _lands(i, p, from, now):
                break

func _lands(i: int, p: Node3D, from: Vector3, to: Vector3) -> bool:
    for limb: Array in p.body():
        var c := Geometry3D.get_closest_points_between_segments(from, to, limb[1], limb[2])
        if c[0].distance_to(c[1]) > limb[3] + FIST:
            continue
        tired[i] = AGAIN
        var hard := clampf(speed[i].length() / 6., .3, 1.2)
        var way_ := speed[i].normalized()
        noise.play("struck" if limb[0] == "head" else "thump", c[0], clampf(hard, .4, 1.), 1.1)
        carry.buzz(i, clampf(.4 + hard * .5, 0., 1.), .08)
        if p.has_method("calm"):
            p._loses(.12 * hard * (1.6 if limb[0] == "head" else 1.), way_, false)
            p.look.jolt(Vector3((p.global_basis.inverse() * way_).z, 0, 0) * 300. * hard)
        else:
            struck(p, limb[0], way_, hard, 0., false)
        return true
    return false
