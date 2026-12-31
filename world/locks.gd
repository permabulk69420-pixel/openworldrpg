extends Node3D
## Locks, and how they are picked: by what the hands feel, and nothing else. Close a hand on the keyhole and there is a pick
## in it. The left one is rolled until it hums, and has to be held there; in the better locks that place wanders. The right
## one is tilted up until it pulses, and held until the pin stays up; then down again, for the next. If the left hand slips
## the last pin falls. If the right one is forced its pick snaps.
##
## So that they cannot be mixed up, the left hand goes by the clock, whether it moves or not: ticks that come faster and
## faster, and then one smooth hum. The right hand only feels what it does itself: grains as the pick goes up, a click, and
## then a pulse that swells.

const Strongbox := preload("strongbox.gd")
const NEAR := .17 # how near a hand has to be to the keyhole
const LOST := .45 # and how far it may get from it
const PICK := .13 # from the keyhole to the fingers
const COMES := .16 # seconds until a hand is there
const STICKS := [Vector3(-.62, -.26, .74), Vector3(.62, -.12, .77)] # which way each pick comes out, seen from in front
const TURNS := .55 # how much of the tilt the pick is seen to make
const MOST := 62. # degrees either way that the left hand may have to look
const GRAIN := 2.5 # degrees between two grains
const REST := 5. # the right hand is down again below this
const SLIPS := .30 # seconds until a pin falls when the left hand is off,
const AGAIN := 1.6 # and until the one before it does

# How many pins there are, how long each is held, how far off either hand may be (degrees), and how far the place wanders.
const LEVELS := [
    {"pins": 2, "long": .9, "roll": 11., "lift": 5.5, "wanders": 0.},
    {"pins": 3, "long": 1., "roll": 9., "lift": 4.5, "wanders": 9.},
    {"pins": 5, "long": 1.1, "roll": 7.5, "lift": 3.8, "wanders": 20.},
]

# When nobody is in: by day the door is open to everybody.
const GONE := {"herb_shop": {"who": "herbalist", "from": 21.5, "to": 6.2, "level": 1, "under": .215, "deep": .030}}

@export var world: Node3D
@export var doors: Node3D
@export var day: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var things: Node3D

class Lock:
    var at: Transform3D # the keyhole, and +z comes out of it
    var level := 0
    var shut := true
    var spare := false # what snaps in this one is not missed
    var key := &"" # the thing that opens it, if there is one
    var ring := Vector3.INF # a ring beside it, which a hand may want instead
    var plate: MeshInstance3D
    var paint: ShaderMaterial
    signal opened

var all: Array[Lock] = []
var at_doors := {} # those of doors, by the room behind it
var lock: Lock # the one that is being picked
var here: Array[bool] = [false, false] # which hands are at it
var near: Array[bool] = [false, false]
var came: Array[float] = [0., 0.]
var zero: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY] # how each was held when it came
var picks: Array[MeshInstance3D] = []
var paint := ShaderMaterial.new()

var roll := 0. # what the left hand does, in degrees,
var tilt := 0. # and the right one
var place := 0. # where the left one has to be
var wide := 0. # how far it wanders at the moment
var time := 0.
var on := false # it is there
var off := 0. # for how long it has not been
var pins := 0
var lift := 20. # where the pin will stay
var held := 0. # how long it has been held there
var caught := false # the right hand is at that height
var down := true # and it has been down since the last one
var strain := 0.
var felt := 0. # the tilt at the last grain
var next: Array[float] = [0., 0.]

func _ready() -> void:
    process_priority = 11 # before the doors and the chest look for a hand
    paint.shader = preload("res://things/thing.gdshader")
    paint.set_shader_parameter("albedo", preload("res://world/lock_albedo.jpg"))
    paint.set_shader_parameter("shine", .35)
    for name_: String in ["wrench", "pick"]:
        var m := part(name_)
        m.visible = false
        add_child(m)
        picks.append(m)
    doors.went.connect(_went)
    if not doors.is_node_ready():
        await doors.ready
    doors.locks = self
    for d in doors.outside:
        if GONE.has(d.room):
            var g: Dictionary = GONE[d.room]
            var side := Vector3.UP.cross(d.out).normalized()
            var l := make(Transform3D(Basis(side, Vector3.UP, side.cross(Vector3.UP)), d.ring - Vector3.UP * float(g.under) - d.out * float(g.deep)), g.level, self)
            l.ring = d.ring
            l.shut = false
            at_doors[d.room] = l

## One of the things in lock.glb, by itself.
func part(name_: String) -> MeshInstance3D:
    var from: Node3D = preload("res://world/lock.glb").instantiate()
    var m := MeshInstance3D.new()
    m.mesh = (from.get_node(name_) as MeshInstance3D).mesh
    m.material_override = paint.duplicate()
    m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    m.visibility_range_end = 30.
    from.free()
    return m

func make(at: Transform3D, level: int, parent: Node3D) -> Lock:
    var l := Lock.new()
    l.at = at
    l.level = level
    l.plate = part("plate")
    l.paint = l.plate.material_override
    parent.add_child(l.plate)
    l.plate.global_transform = at
    all.append(l)
    return l

func _went(where: String) -> void:
    _leave()
    if Strongbox.WHERE.has(where):
        var box := Strongbox.new(self)
        box.position = Strongbox.WHERE[where][0]
        box.rotation.y = Strongbox.WHERE[where][1]
        doors.room.add_child(box)
    all = all.filter(func(l: Lock) -> bool: return is_instance_valid(l.plate) and (l.plate.get_parent() == self or not l.plate.get_parent().bolts or doors.room and doors.room.is_ancestor_of(l.plate)))

# ------------------------------------------------------------------ doors

static func _within(g: Dictionary, hour: float) -> bool:
    return hour >= float(g.from) or hour < float(g.to)

## Is this door locked?
func bars(room: String) -> bool:
    return at_doors.has(room) and (at_doors[room] as Lock).shut

## Has whoever is in there by day gone home?
func gone(room: String, who: String) -> bool:
    return GONE.has(room) and GONE[room].who == who and _within(GONE[room], day.hour)

var by_night := {} # what was so when it was last looked at

func _process(delta: float) -> void:
    for room: String in at_doors:
        var now := _within(GONE[room], day.hour)
        if by_night.get(room) != now:
            by_night[room] = now
            (at_doors[room] as Lock).shut = now
            if not now and lock == at_doors[room]:
                _leave()
    for l in all:
        l.plate.visible = l.at.origin.distance_to(head.global_position) < doors.FETCH and (l.ring == Vector3.INF or not doors.room)
        if l.plate.visible:
            l.paint.set_shader_parameter("shade", world.light_at(l.at.origin + l.at.basis.z * .2))
    if lock:
        _keep(delta)
    _look()
    if lock:
        time += delta
        _left(delta)
        _right(delta)
        if lock:
            _show(delta)

# ------------------------------------------------------------------ coming and going

func _look() -> void:
    for i in 2:
        if carry.holds[i] == &"thing" and not lock:
            for l in all:
                if l.key and l.shut and l.plate.visible and carry.at(i).distance_to(l.at.origin) < NEAR and things.held(i, l.key):
                    _turn_key(l, i)
        var found: Lock
        if carry.seen[i] and carry.holds[i] == &"" and not doors.busy and not doors.riding:
            for l in all:
                var p: Vector3 = carry.at(i)
                if l.shut and l.plate.visible and (not lock or l == lock) and p.distance_to(l.at.origin) < NEAR and p.distance_to(l.at.origin) < p.distance_to(l.ring):
                    found = l
        if found and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = found != null
        if found and found.key and things.bag.get(found.key, 0) > 0 and carry.just[i]:
            _turn_key(found, i)
            continue
        if not found or not carry.just[i]:
            continue
        if not found.spare and things.bag.get(&"picks", 0) < 1:
            carry.buzz(i, .7, .06)
            combat.noise.play("knock", found.at.origin, .4, 1.4)
            continue
        if not lock:
            lock = found
            _begin()
        here[i] = true
        came[i] = 0.
        zero[i] = _way(i)
        next[i] = .12
        carry.holds[i] = &"pick"
        carry.buzz(i, .4, .04)
        combat.noise.play("scratch", lock.at.origin, .8)
        if i == 0:
            on = false
            off = 0.
            _hide()
        else:
            down = true
            caught = false
            held = 0.
            felt = 0.
            strain = 0.

func _turn_key(l: Lock, i: int) -> void:
    l.shut = false
    carry.buzz(i, .9, .16)
    combat.noise.play("scratch", l.at.origin, .6)
    combat.noise.play("bolt", l.at.origin, 1.)
    l.opened.emit()

func _begin() -> void:
    pins = 0
    time = randf() * 60.
    _next_pin()

## Where the left hand has to look: well away from how it is held now.
func _hide() -> void:
    place = randf_range(20., MOST - 8.) * [-1., 1.].pick_random()

func _next_pin() -> void:
    var was := lift
    while absf(lift - was) < 4.:
        lift = randf_range(13., 32.)
    held = 0.
    caught = false

## How a hand is held, in the space the player walks round in.
func _way(i: int) -> Basis:
    var space: Node3D = head.get_parent()
    return space.global_basis.orthonormalized().inverse() * carry.controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis).orthonormalized()

func _keep(_delta: float) -> void:
    for i in 2:
        if here[i] and (not carry.closed[i] or carry.at(i).distance_to(lock.at.origin) > LOST or doors.busy):
            _free(i)
    if not here[0] and not here[1]:
        _leave()

func _free(i: int) -> void:
    here[i] = false
    carry.holds[i] = &""
    picks[i].visible = false
    if i == 0:
        # Nothing keeps them up any more.
        if pins > 0:
            combat.noise.play("fall", lock.at.origin, 1.)
        pins = 0
        on = false

func _leave() -> void:
    for i in 2:
        if here[i]:
            _free(i)
    lock = null

# ------------------------------------------------------------------ the left hand

func _left(delta: float) -> void:
    if not here[0]:
        return
    var l: Dictionary = LEVELS[lock.level]
    # How far it has been rolled about the way it points.
    var q := (zero[0].inverse() * _way(0)).get_rotation_quaternion()
    roll = rad_to_deg(wrapf(2. * atan2(q.z, q.w), -PI, PI))
    wide = float(l.wanders) * (sin(time * .53) * .65 + sin(time * .31 + 1.) * .35)
    var far := absf(roll - place - wide)
    var room := float(l.roll) * (1.3 if on else 1.)
    if far < room:
        if not on:
            on = true
            carry.buzz(0, .85, .035)
            combat.noise.play("scratch", lock.at.origin, .9, .8)
            next[0] = .08
        off = 0.
    else:
        on = false
        off += delta
        if pins > 0 and off > SLIPS:
            pins -= 1
            off = SLIPS - AGAIN
            carry.buzz(0, 1., .09)
            next[0] = .22
            combat.noise.play("fall", lock.at.origin, 1.)
            _next_pin()
    next[0] -= delta
    if next[0] > 0.:
        return
    if on:
        # Smooth, and it frays before it is lost.
        var edge := smoothstep(.62, 1., far / room)
        carry.buzz(0, .26 if randf() > edge * .7 else [.04, .75].pick_random(), .07)
        next[0] = .05
    else:
        var close := clampf(1. - (far - room) / 62., 0., 1.)
        carry.buzz(0, lerpf(.12, .62, close * close), .02)
        next[0] = lerpf(.55, .085, pow(close, .8))

# ------------------------------------------------------------------ the right hand

func _right(delta: float) -> void:
    if not here[1]:
        return
    var l: Dictionary = LEVELS[lock.level]
    var up := rad_to_deg(asin(clampf(-_way(1).z.y, -1., 1.)) - asin(clampf(-zero[1].z.y, -1., 1.)))
    if up < 0.:
        # Lower than it began: from here on this is down.
        zero[1] = _way(1)
        up = 0.
    tilt = up
    next[1] -= delta
    var strained := false
    if tilt < REST:
        if not down:
            down = true
            carry.buzz(1, .25, .02)
        held = 0.
        caught = false
        felt = tilt
    elif not on or not here[0]:
        # Nothing gives as long as the other one is not where it should be.
        held = 0.
        caught = false
        var much := clampf((tilt - REST) / 18., 0., 1.)
        if next[1] < 0.:
            carry.buzz(1, lerpf(.22, .95, much), .05)
            next[1] = .13
        if tilt > 17.:
            strained = true
            strain += delta / 1.1
    elif down:
        var over := tilt - lift
        var room := float(l.lift) * (1.35 if caught else 1.)
        if over < -room:
            caught = false
            held = maxf(0., held - delta * 2.)
            if absf(tilt - felt) > GRAIN:
                felt = tilt
                carry.buzz(1, lerpf(.16, .42, tilt / lift), .016)
                if randf() < .5:
                    combat.noise.play("scratch", lock.at.origin, .35)
        elif over <= room:
            if not caught:
                caught = true
                carry.buzz(1, .9, .03)
                combat.noise.play("scratch", lock.at.origin, 1., .7)
                next[1] = .16
            held += delta
            felt = tilt
            if next[1] < 0.:
                var e := held / float(l.long)
                carry.buzz(1, lerpf(.30, .85, e), .035)
                next[1] = lerpf(.17, .085, e)
            if held > float(l.long):
                _stays(l)
        else:
            # Too far: it bites, and then it breaks.
            caught = false
            held = 0.
            strained = true
            strain += delta * (.45 + (over - room) / 9.)
            if next[1] < 0.:
                carry.buzz(1, lerpf(.65, 1., clampf((over - room) / 10., 0., 1.)), .045)
                next[1] = .06
    if not strained:
        strain = maxf(0., strain - delta * .8)
    if strain > 1. and here[1]:
        _snap()

func _stays(l: Dictionary) -> void:
    pins += 1
    down = false
    carry.buzz(1, 1., .08)
    next[1] = .3
    combat.noise.play("pin", lock.at.origin, 1.)
    if pins < int(l.pins):
        _next_pin()
        return
    var done := lock
    done.shut = false
    for i in 2:
        carry.buzz(i, 1., .20)
    combat.noise.play("bolt", done.at.origin, 1.)
    _leave()
    done.opened.emit()

func _snap() -> void:
    strain = 0.
    carry.buzz(1, 1., .18)
    combat.noise.play("snap", lock.at.origin, 1.)
    if not lock.spare:
        things.bag[&"picks"] = maxi(0, things.bag.get(&"picks", 0) - 1)
        things.changed.emit()
    _free(1)

# ------------------------------------------------------------------ what is seen

func _show(delta: float) -> void:
    for i in 2:
        picks[i].visible = here[i]
        if not here[i]:
            continue
        came[i] = minf(came[i] + delta / COMES, 1.)
        var stick: Vector3 = STICKS[i]
        if i == 1:
            stick = stick.rotated(Vector3.RIGHT, deg_to_rad(tilt * TURNS))
        var z := (lock.at.basis * stick).normalized()
        # The hand is where it is, but for this: it lies along the pick, and rolls with the real one.
        var lies: Transform3D = combat.GRIPS[["left", "right"][i]].arrow.lies
        var real: Transform3D = hands.hands[i].global_transform * lies
        var y := (real.basis.y - z * real.basis.y.dot(z)).normalized()
        var b := Basis(y.cross(z), y, z)
        var goes := Transform3D(b, lock.at.origin + z * (PICK + .030))
        var e := smoothstep(0., 1., came[i])
        if strain > .15 and i == 1:
            goes.origin += Vector3(randf_range(-1., 1.), randf_range(-1., 1.), 0.) * .0008 * minf(strain, 1.)
        combat.hold(i, "arrow", Transform3D(Basis(real.basis.get_rotation_quaternion().slerp(b.get_rotation_quaternion(), e)), real.origin.lerp(goes.origin, e)))
        picks[i].global_transform = Transform3D(b, lock.at.origin)
        (picks[i].material_override as ShaderMaterial).set_shader_parameter("shade", world.light_at(lock.at.origin + z * .1))
