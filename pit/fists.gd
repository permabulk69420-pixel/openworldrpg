extends Node3D
## Your own fists, against a man who has nothing but his. A closed hand that moves fast enough is a blow, and where it meets
## him is where it lands. Your hands also cover you: one that is up on its side keeps his fist from your head, one held
## lower keeps it from your ribs, and you can always not be there. Every blow costs breath, thrown or taken.

const TOUCH := 1.3 # metres a second. Slower than this a hand is only a hand
const THROWN := 2.6 # and from here on it costs breath, whether it meets anything or not
const FULL := 4.8 # as hard as it gets
const ROUND := .048 # how thick a fist is
const AHEAD := .05 # from where the hand is held to the knuckles
const AGAIN := .13 # how far back it has to come before it can land again
# --- breath
const COSTS := .042 # of all of it, for every blow, and
const COSTS_FAST := .009 # for every metre a second of it
const COMES := .16 # back in a second, if you leave off
const COMES_SLOW := .035
const RESTS := .55 # seconds after a blow before it does
const GONE := .10 # you have none left, until there is
const BACK := .42 # this much again
# --- what you can take
const HEAD := .145
const RIBS := .085
const CLEARS := .055 # of it goes again in a second, after
const CALM := 2.5 # seconds without a blow

var pit: Node3D
var head: Node3D
var hands: Node3D
var carry: Node3D
var player: CharacterBody3D
var at: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var speed: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # against your own body, not the ground
var was := [Vector3.INF, Vector3.INF]
var own := [Vector3.INF, Vector3.INF]
var ready_: Array[bool] = [true, true]
var met_at := [Vector3.ZERO, Vector3.ZERO]
var thrown: Array[bool] = [false, false]
var breath := 1.
var winded := false
var idle := 9.
var daze := 0. # 1 and you go down
var calm := 9.
var pant := AudioStreamPlayer.new()
signal struck_him(where: int, hard: float)

func _ready() -> void:
    process_priority = 11
    pant.stream = load("res://pit/sound/pant.ogg")
    pant.stream.loop = true
    add_child(pant)

func empty(i: int) -> bool:
    return carry.seen[i] and carry.holds[i] == &""

## Both of them up, closed and empty.
func up() -> bool:
    for i in 2:
        if not empty(i) or not carry.closed[i] or carry.at(i).y < head.global_position.y - .60:
            return false
    return true

func _process(delta: float) -> void:
    delta = clampf(delta, .001, .05)
    var stand := player.global_transform.affine_inverse()
    for i in 2:
        var c: XRController3D = hands.controllers[i]
        var ahead: Vector3 = -(c.global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
        var now := c.global_position + ahead * AHEAD
        var mine := stand * now
        if own[i] == Vector3.INF or mine.distance_to(own[i]) > .6:
            own[i] = mine
            was[i] = now
        speed[i] = speed[i].lerp(player.global_basis * ((mine - own[i]) / delta), .6)
        own[i] = mine
        at[i] = now
        _blow(i, was[i], now)
        was[i] = now
    _breathe(delta)
    calm += delta
    if calm > CALM:
        daze = maxf(0., daze - delta * CLEARS)

func _blow(i: int, a: Vector3, b: Vector3) -> void:
    var fast := speed[i].length()
    if fast < 1.:
        thrown[i] = false
    if not empty(i) or not carry.closed[i] or not pit.on():
        return
    if fast > THROWN and not thrown[i]:
        thrown[i] = true
        tire(COSTS + COSTS_FAST * fast)
        if fast > 3.6:
            pit.sound("past", b, clampf(fast / 9., .2, .8))
    if not ready_[i]:
        ready_[i] = b.distance_to(met_at[i]) > AGAIN and speed[i].dot(met_at[i] - b) < 0. or fast < .7
        return
    if fast < TOUCH:
        return
    var limbs: Array = pit.boxer.body()
    var n := clampi(ceili(a.distance_to(b) / .03), 1, 14)
    for k in n:
        var p := a.lerp(b, (k + 1.) / n)
        for limb: Array in limbs:
            var c := Geometry3D.get_closest_point_to_segment(p, limb[1], limb[2])
            if p.distance_to(c) < limb[3] + ROUND:
                _lands(i, limb[0], p, c)
                return

func _lands(i: int, what: String, p: Vector3, c: Vector3) -> void:
    var v := speed[i]
    var into := maxf(v.dot((c - p).normalized()), v.length() * .7)
    if into < TOUCH * .8:
        return
    ready_[i] = false
    met_at[i] = p
    var way := v.normalized()
    var weak := lerpf(.35, 1., smoothstep(0., .35, breath))
    var hard := clampf((into - 1.) / (FULL - 1.), .12, 1.25) * weak
    if what == "arm":
        pit.sound("arm", p, clampf(.35 + hard * .6, .3, 1.))
        carry.buzz(i, clampf(.30 + hard * .4, 0., .8), .06)
        pit.boxer.blocked(way, hard)
        tire(.015)
        pit.stir(.06)
        return
    var local: Vector3 = pit.boxer.global_transform.affine_inverse() * p
    var where := (0 if local.x > 0. else 1) + (0 if what == "head" else 2)
    pit.sound("face" if what == "head" else "ribs", p, clampf(.35 + hard * .75, .3, 1.))
    carry.buzz(i, clampf(.45 + hard * .6, 0., 1.), .07 + .06 * hard)
    pit.boxer.hit(where, way, hard)
    pit.stir(.25 * hard)
    if hard > .75 or pit.boxer.life <= 0.:
        pit.cheer("roar" if hard > .95 else "")
    struck_him.emit(where, hard)

func tire(much: float) -> void:
    breath = maxf(0., breath - much)
    idle = 0.
    if breath < GONE:
        winded = true

func _breathe(delta: float) -> void:
    idle += delta
    breath = minf(1., breath + delta * (COMES if idle > RESTS else COMES_SLOW))
    if breath > BACK:
        winded = false
    var much := smoothstep(.62, .12, breath)
    if winded:
        much = 1.
    if much > .02:
        if not pant.playing:
            pant.play(randf() * 3.)
        pant.volume_db = linear_to_db(much * .85) - 1.
        pant.pitch_scale = lerpf(.92, 1.06, much)
    elif pant.playing:
        pant.stop()

# ------------------------------------------------------------------ what comes the other way

## Is there a hand of yours in the way? 0 and 1 are your head, left and right, 2 and 3 your ribs.
func covered(where: int) -> bool:
    var t: Transform3D = carry.trunk()
    var inside := t.affine_inverse()
    for i in 2:
        if not carry.seen[i] or speed[i].length() > 3.4:
            continue
        var p: Vector3 = inside * carry.at(i)
        if where % 2 == 1:
            p.x = -p.x # now your side of it is always negative
        if p.x < -.44 or p.x > .07 or p.z > .02 or p.z < -.62:
            continue
        if where < 2 and p.y > -.17 and p.y < .34 or where >= 2 and p.y > -.66 and p.y < -.08:
            return true
    return false

## The places that nothing covers.
func open() -> Array:
    return range(4).filter(func(q: int) -> bool: return not covered(q))

## His fist is on its way in: has it got there, and what is in its way?
func meet(boxer: Node3D) -> void:
    var k: Vector3 = boxer.body_.knuckles[boxer.hand]
    var where: int = (0 if boxer.hand == 1 else 1) + (0 if boxer.blow.high else 2)
    var eyes := head.global_position
    var there: bool
    if boxer.blow.high:
        there = k.distance_to(eyes + head.global_basis.z * .06 + Vector3.DOWN * .03) < .215
    else:
        var back := head.global_basis.z
        back.y = 0.
        var down := eyes + back.normalized() * .07
        there = k.distance_to(Geometry3D.get_closest_point_to_segment(k, down + Vector3.DOWN * .34, down + Vector3.DOWN * .74)) < .25
    var touched := range(2).any(func(i: int) -> bool: return carry.seen[i] and k.distance_to(carry.at(i)) < .115)
    if not there and not touched:
        return
    var way: Vector3 = boxer.global_basis.z
    if touched or covered(where):
        boxer.landed(true)
        pit.sound("arm", k, 1.)
        for i in 2:
            carry.buzz(i, .75 if boxer.heavy else .5, .09)
        tire(.16 if boxer.heavy else .045)
        if boxer.heavy:
            # A hand in the way of all his weight is only a hand.
            daze += .07
            calm = 0.
            player.shove(way * 1.5)
        pit.stir(.1)
        return
    boxer.landed(false)
    daze += (HEAD if boxer.blow.high else RIBS) * float(boxer.style.hits) * (1.9 if boxer.heavy else 1.)
    calm = 0.
    if not boxer.blow.high:
        tire(.18)
    player.shove(way * (1.9 if boxer.heavy else .7))
    pit.hurt(boxer.blow.high, boxer.heavy)
