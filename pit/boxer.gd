extends "res://people/person.gd"
## A man who fights with his fists. There are four places to hit him, and to be hit by him: the head and the body, each on
## the left and on the right. Each of his arms covers its own side, high or low, never both. What you go for again and again
## he covers, and then the other is open. While one arm strikes, its side is open too.
## How he moves is taken from real boxers (blows.gd): here it is only decided what he does, when, and where it lands.

const Arms := preload("res://people/arms.gd")
const Blows := preload("blows.gd")
enum {WAIT, READY, WIND, STRIKE, RETURN, REEL, DOWN, RISE}

# --- where he stands
const STAND_OFF := 1.12 # how far away he likes to be, from head to head
const TOO_CLOSE := .80
const LUNGE := .50 # how far he comes in with it. Be further back than that and he misses
const WALK := 1.15
const CIRCLE := .38
# --- his blows
const WIND_UP := .54 # drawing back the fist: what you read
const HANG := .07
const SWING := .21 # from there until it lands
const BACK := .38 # and until his hand covers him again
const BOUNCE := .72 # how fast he does it, against the man it was taken from
const NEXT := .60 # of the wind-up, for the second and third of a row
const HEAVY_WIND := 1.05
const HEAVY_BACK := 1.15
# --- being hit
const REELS := .52
const SEES := .15 # before he answers a blow he sees coming

# How somebody fights. `wind` is how long he takes to draw back, `row` how often it is one, two or three, `heavy` how often he
# puts all of himself into one, `sees` how many of your blows he gets an arm to, `rest` how long he waits, `life` how much
# he can take, `hits` how hard he hits, `lungs` how many blows he has in him.
const STYLE := {"wind": 1.12, "row": [.50, .36, .14], "heavy": .20, "sees": .30, "rest": [.75, 1.7], "life": 1.5, "hits": 1., "lungs": 9.}

# His arm when it covers his ribs, seen from his chest: left is +x, forward is +z. It is the left one; the other is mirrored.
const LOW := {"at": Vector3(.115, -.015, .285), "way": Vector3(-.30, .74, .60), "thumb": Vector3(-.60, .45, -.65), "elbow": Vector3(.55, -1, -.25)}
# When both cover his head they are closer to his chin than the boxer's were.
const CLOSER: Array[Vector3] = [Vector3(.02, .085, -.08), Vector3(.075, .05, -.10)]
const FACE := .54 # his face does not come nearer to yours than this
const NEARER := .80 # and he not nearer than this

var pit: Node3D # pit.gd
var body_: Arms
var state := WAIT
var since := 0.
var style := STYLE
var life := 1.
var wind := 1. # his breath
var worn := 0.
var high: Array[bool] = [true, true] # what each arm covers, left and right
var level: Array[float] = [1., 1.] # and where it is on its way there
var covers := 0. # until he thinks again
var hurts := [0., 0., 0., 0.] # how much he has had of late: head left, head right, body left, body right
var seen: Array[float] = [9., 9.] # your fists: since he made up his mind about this blow of each
var answer := [] # [arm, high, when]
var hand := 0 # the one that strikes
var blow: Dictionary # is it high
var blow_name := ""
var blows: Blows
var clip: Blows.Clip
var played := 0. # how far into it he is
var jammed := false # it has met something and goes no further
var bounce := 0.
var pose := PackedVector3Array() # as he stands now
var left_over := PackedVector3Array() # what is still to be made up of how he stood before
var fades := 1.
var fade_long := .2
var row := 1
var opening := true
var heavy := false
var done := false # this blow has met something, or gone by
var aim := Vector3.ZERO
var rest := 1.
var lunge := 0.
var circle := 1.
var circle_for := 2.
var travel := Vector3.ZERO
var stung := 9.
var shaken := [Vector3.ZERO, Vector3.ZERO]
var post := Vector3.ZERO # where he waits, and
var post_way := 0. # looks

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    hours = Vector2(-1., 25.)
    body_ = Arms.new()
    body_.ground = world.height_at
    body_.influence = 0.
    body_.active = false
    body_.stance = [Vector3(.05, 0, .23), Vector3(-.07, 0, -.23)]
    body_.toes = [-14., -46.]
    skeleton.add_child(body_)
    skeleton.move_child(body_, look.get_index())
    blows = Blows.new(body_)

## On the floor of the room. The light hangs over the middle, so his shadow points away from there.
func settle(_floor := 0.) -> bool:
    global_position.y = world.height_at(0., 0.) + .02
    var out: Vector3 = global_position - pit.middle
    out.y = 0.
    var long := clampf(out.length() * .55, .16, .95)
    out = out.normalized() if out.length() > .02 else Vector3.RIGHT
    shadow.visible = state != DOWN
    shadow.global_transform = Transform3D(Basis(out * long, Vector3.UP, out.cross(Vector3.UP)), global_position + Vector3.UP * .035)
    (shadow.material_override as ShaderMaterial).set_shader_parameter("sun", .75)
    return true

func turned_in() -> bool:
    return false

func fighting() -> bool:
    return state in [READY, WIND, STRIKE, RETURN, REEL]

func waiting() -> bool:
    return state == WAIT

func begin() -> void:
    life = 1.
    wind = 1.
    worn = 0.
    hurts = [0., 0., 0., 0.]
    clips.play("guard", .2)
    body_.active = true
    body_.influence = 0.
    body_.plant(global_transform)
    pose = _guarding(0.)
    fades = 1.
    rest = 1.3
    sharp = true
    _go(READY)

## It is over, whoever has won: back to where he was.
func leave() -> void:
    if state == WAIT:
        return
    body_.active = false
    body_.influence = 0.
    body_.standing = false
    sharp = false
    clips.speed_scale = 1.
    play("idle")
    _go(WAIT)

func _go(to: int) -> void:
    state = to
    since = 0.

static func _mirror(v: Vector3, i: int) -> Vector3:
    return v if i == 0 else Vector3(-v.x, v.y, v.z)

func act(delta: float) -> void:
    since += delta
    match state:
        WAIT:
            var off := post - global_position
            off.y = 0.
            if off.length() > .05:
                global_position += off.limit_length(1.) * minf(1., delta * 1.6)
            var to := player.global_position - global_position
            var want := atan2(to.x, to.z) if to.length() < 4.5 else post_way
            rotation.y = lerp_angle(rotation.y, want, 1. - exp(-delta * 2.4))
            settle()
        DOWN:
            _lie(delta)
        RISE:
            if since > 2.9:
                clips.speed_scale = 1.
                leave()
        _:
            _fight(delta)

# ------------------------------------------------------------------ the fight

func _fight(delta: float) -> void:
    var eyes := player.global_position
    var to := eyes - global_position
    to.y = 0.
    var far := to.length()
    var way := to / maxf(far, .01)
    var turning := 9. if state in [READY, WIND, RETURN] else (2.5 if state == STRIKE else 3.5)
    rotation.y = lerp_angle(rotation.y, atan2(way.x, way.z), 1. - exp(-delta * turning))
    body_.influence = move_toward(body_.influence, 1., delta * 4.)
    stung += delta
    for i in 4:
        hurts[i] *= exp(-delta * .14)
    wind = minf(1., wind + delta * (.10 if state == READY else .02))
    var tired := smoothstep(.45, .10, wind)
    var walk := Vector3.ZERO
    _guard(delta)
    bounce += delta * BOUNCE * lerpf(1., .7, maxf(tired, worn))
    var next := _guarding(tired)
    match state:
        READY:
            walk = _footwork(delta, far, way)
            _watch()
            rest -= delta * lerpf(1., .55, tired)
            if rest <= 0. and far < STAND_OFF + .40 and body_.influence > .95:
                _choose()
                next = _striking()
        WIND:
            var long := _wind_for()
            var k := clampf(since / long, 0., 1.)
            # He is back there soon, and then hangs for a moment: that is when you see it.
            var first := 0. if opening else clip.back * .4
            played = lerpf(first, clip.back, 1. - pow(1. - k, 1.8 if heavy else 1.35))
            next = _striking()
            walk = way * clampf((far - STAND_OFF + .10) * 2.6, -.6, 1.3)
            if since > long + (HANG * 1.8 if heavy else HANG):
                aim = _target(eyes)
                var reach: Vector3 = clip.at(clip.lands)[Blows.FIST_L + hand]
                var trunk := blows.chest(clip.at(clip.lands))
                var face := (trunk * (body_.rest[&"head"].origin - body_.rest[&"spine_03"].origin)).z
                lunge = clampf(far - maxf(maxf(reach.z - .02, face + FACE), NEARER), 0., LUNGE + (.18 if heavy else 0.))
                done = false
                jammed = false
                wind = maxf(0., wind - (1.8 if heavy else 1.) / float(style.lungs))
                _go(STRIKE)
        STRIKE:
            var long := SWING * (1.2 if heavy else 1.)
            if since < long * .45 and not heavy:
                aim = aim.lerp(_target(eyes), 1. - exp(-delta * 12.))
            var on := since / long
            played = lerpf(clip.back, clip.lands, minf(on, 1.)) + (0. if jammed else maxf(0., since - long))
            next = _striking()
            on = minf(on, 1.)
            walk = way * lunge * 6. * on * (1. - on) / long
            travel = walk
            if not done and since > long * .74 and body_.influence > .9:
                pit.fists.meet(self)
            if since > long * 1.30:
                if not done:
                    done = true
                    pit.missed(body_.knuckles[hand])
                if _next(far):
                    next = _striking()
                else:
                    rest = randf_range(style.rest[0], style.rest[1])
                    _go(RETURN)
        RETURN:
            var long := (HEAVY_BACK if heavy else BACK) * lerpf(1., 1.6, tired)
            played += delta * (clip.long - clip.lands) / long
            # One that met something comes straight back, one that did not swings through.
            var home := smoothstep(.40, 1., since / long)
            if jammed:
                played = minf(played, clip.lands + .06)
                home = smoothstep(.02, .55, since / long) if heavy else smoothstep(0., .75, since / long)
            next = Blows.mix(_striking(), next, home)
            if heavy:
                # He has thrown himself after it and has to find his feet: nothing covers him until he has.
                var lost := smoothstep(1., .55, since / long) * smoothstep(0., .25, since / long)
                next[Blows.PELVIS] += Vector3(4, 0, 0) * lost
                next[Blows.SPINE] += Vector3(9, 0, 0) * lost
                for i in 2:
                    next[Blows.FIST_L + i] += _mirror(Vector3(.06, -.26, .0), i) * lost
            walk = Vector3.ZERO if heavy else _footwork(delta, far, way) * .6
            if since > long:
                heavy = false
                _go(READY)
        REEL:
            var k := 1. - smoothstep(REELS * .35, REELS, since)
            next[Blows.PELVIS] += Vector3(-7, 0, 0) * k
            next[Blows.SPINE] += Vector3(-20, 2, 0) * k
            next[Blows.HIP] += Vector3(0, .02, -.07) * k
            for i in 2:
                next[Blows.FIST_L + i] += _mirror(Vector3(.10, -.16, -.04), i) * k
            walk = -way * .9 * exp(-since * 4.)
            if since > REELS * lerpf(1., 1.5, worn):
                rest = randf_range(.25, .9)
                heavy = false
                # He has learnt something.
                covers = 0.
                _go(READY)
    _move(walk, delta)
    # Whatever he begins, he begins from how he stands.
    if left_over.is_empty() and fades < 1.:
        left_over = pose.duplicate()
        for i in Blows.ALL:
            left_over[i] -= next[i]
    if fades < 1.:
        fades = minf(1., fades + delta / fade_long)
        var k := 1. - smoothstep(0., 1., fades)
        for i in Blows.ALL:
            next[i] += left_over[i] * k
    pose = next
    _shake(delta)
    _pose(tired)

## From now on he does something else, and has so long to come over to it.
func _over(long: float) -> void:
    fades = 0.
    fade_long = long
    left_over = PackedVector3Array()

## On his toes, each arm where it covers what it covers. The hands sink when he has no breath left.
func _guarding(tired: float) -> PackedVector3Array:
    var p: PackedVector3Array = blows.clips.guard.round_(bounce)
    p[Blows.SPINE] += Vector3(5. * tired, 0, 0)
    for i in 2:
        p[Blows.FIST_L + i] += CLOSER[i] + Vector3(0, -.10 * tired, 0)
        _lower(p, i)
    return p

## That arm goes down to his ribs, as far as it has come.
func _lower(p: PackedVector3Array, i: int) -> void:
    var low := 1. - smoothstep(0., 1., level[i])
    if low <= 0.:
        return
    var trunk := blows.chest(p)
    p[Blows.FIST_L + i] = p[Blows.FIST_L + i].lerp(trunk * _mirror(LOW.at, i), low)
    p[Blows.POINTS_L + i] = p[Blows.POINTS_L + i].lerp(trunk.basis * _mirror(LOW.way, i), low)
    p[Blows.THUMB_L + i] = p[Blows.THUMB_L + i].lerp(trunk.basis * _mirror(LOW.thumb, i), low)
    p[Blows.ELBOW_L + i] = p[Blows.ELBOW_L + i].lerp(trunk.basis * _mirror(LOW.elbow, i), low)


## The blow as far as it has come, with the other arm where it covers him. The nearer it is to landing, the more it goes where
## he aims, and no more than that when it goes back.
func _striking() -> PackedVector3Array:
    var p := clip.at(played)
    _lower(p, 1 - hand)
    if state in [STRIKE, RETURN]:
        var near := smoothstep(clip.back, clip.lands, played) * (1. - smoothstep(clip.lands + .05, clip.lands + .30, played))
        var off: Vector3 = global_transform.affine_inverse() * aim - clip.at(clip.lands)[Blows.FIST_L + hand]
        p[Blows.FIST_L + hand] += off.limit_length(.45) * near
    return p

## Where on you this one is meant to land. His right hand comes at your left.
func _target(eyes: Vector3) -> Vector3:
    var side := global_basis.x * (.045 if hand == 0 else -.045)
    return eyes + side + (Vector3.DOWN * .07 if blow.high else Vector3.DOWN * .50)

func _wind_for() -> float:
    var slow: float = style.wind * lerpf(1., 1.25, worn)
    return HEAVY_WIND * sqrt(slow) if heavy else WIND_UP * slow * (1. if opening else NEXT)

func _choose() -> void:
    opening = true
    heavy = randf() < style.heavy * lerpf(1., .4, worn) and wind > .35
    row = 1
    var r := randf()
    if not heavy and wind > .3 and r > style.row[0]:
        row = 2 if r < style.row[0] + style.row[1] else 3
    # He likes to go where you have no hand.
    var open: Array = pit.fists.open()
    var best := randi() % 4
    if open and randf() < .55:
        best = open.pick_random()
    _begin(best)

## 0 and 1 are your head, left and right, 2 and 3 your body.
func _begin(where: int) -> void:
    hand = 1 if where % 2 == 0 else 0 # his right is on your left
    blow_name = "ribs" if where >= 2 else ("heavy" if heavy else ("hook" if randf() < .45 else "straight"))
    blow = {"high": where < 2}
    clip = blows.clips[blow_name + ("_l" if hand == 0 else "_r")]
    played = 0.
    _over(.22 if opening else .15)
    _go(WIND)

func _next(far: float) -> bool:
    if row <= 1 or far > STAND_OFF + .5:
        row = 1
        return false
    row -= 1
    opening = false
    var other := 0 if hand == 0 else 1 # the hand that is still back
    _begin(other + (2 if randf() < .4 else 0))
    return true

func _footwork(delta: float, far: float, way: Vector3) -> Vector3:
    circle_for -= delta
    if circle_for < 0.:
        circle = [-1., 1., 0.].pick_random()
        circle_for = randf_range(1.2, 3.)
    var out := far - STAND_OFF
    var walk := Vector3.ZERO
    if out > .08:
        walk = way * minf(out * 3., 1.) * WALK * lerpf(1., .65, worn)
    elif out < -.10:
        walk = -way * minf(-out * 3., 1.) * (.95 if far < TOO_CLOSE else .42)
    return walk + way.cross(Vector3.UP) * circle * CIRCLE

func _move(walk: Vector3, delta: float) -> void:
    travel = travel.lerp(walk, 1. - exp(-delta * (60. if state == STRIKE else 8.)))
    var next := global_position + travel * delta
    var out := Vector2(next.x - pit.middle.x, next.z - pit.middle.z)
    if out.length() > pit.wide - .30:
        out = out.normalized() * (pit.wide - .30)
        next.x = pit.middle.x + out.x
        next.z = pit.middle.z + out.y
    var went := (next - global_position) / maxf(delta, .001)
    global_position = next
    settle()
    body_.going = Vector3(went.x, 0, went.z)
    body_.walk(global_transform, delta)

func _pose(tired: float) -> void:
    for i in 2:
        body_.fist[i] = global_transform * pose[Blows.FIST_L + i]
        body_.points[i] = global_basis * pose[Blows.POINTS_L + i]
        body_.thumb[i] = global_basis * pose[Blows.THUMB_L + i]
        body_.elbow[i] = pose[Blows.ELBOW_L + i]
        body_.turn[i] = clampf(pose[Blows.TURN][i], -65., 65.)
        body_.lift[i] = pose[Blows.LIFT][i]
        body_.firm[i] = move_toward(body_.firm[i], 1. if i == hand and state == STRIKE else 0., get_process_delta_time() * 12.)
    var b := pose[Blows.PELVIS]
    var s := pose[Blows.SPINE]
    var puff := sin(Time.get_ticks_msec() * lerpf(.0022, .0062, maxf(tired, worn * .7))) * lerpf(.9, 3.2, tired)
    body_.pelvis = b + shaken[0] * .30
    body_.spine = s + shaken[0] * .8 + Vector3(puff, 0, 0)
    var chest := body_.pelvis + body_.spine
    # He keeps his chin down and his eyes on you, unless somebody has just moved his head for him.
    body_.head = Vector3(-(b.x + s.x) * .62, -chest.y, -(b.z + s.z) * .7) + shaken[0] * 1.15
    body_.hip = pose[Blows.HIP]

func _shake(delta: float) -> void:
    var x: Vector3 = shaken[0]
    var v: Vector3 = shaken[1]
    v += (-x * 95. - v * 9.5) * delta
    x += v * delta
    shaken = [x.limit_length(55.), v]

# ------------------------------------------------------------------ what he covers

func _guard(delta: float) -> void:
    covers -= delta
    if covers < 0.:
        covers = randf_range(.7, 1.7)
        for i in 2:
            var top: float = hurts[i] + .35
            var low: float = hurts[2 + i] + .20
            high[i] = randf() < top * top / (top * top + low * low)
    if answer and since >= 0.:
        answer[2] -= delta
        if answer[2] <= 0.:
            high[answer[0]] = answer[1]
            covers = maxf(covers, .35)
            answer = []
    for i in 2:
        level[i] = move_toward(level[i], 1. if high[i] else 0., delta / .17)

## Your fists: does he see where one is going, and get an arm there?
func _watch() -> void:
    for i in 2:
        seen[i] += get_process_delta_time()
        var v: Vector3 = pit.fists.speed[i]
        if v.length() < 1.8:
            if seen[i] > .25:
                seen[i] = 9.
            continue
        if seen[i] < 9.:
            continue
        var p: Vector3 = pit.fists.at[i]
        var to := global_position + Vector3.UP * 1.35 - p
        if v.normalized().dot(to.normalized()) < .5:
            continue
        seen[i] = 0.
        # Twice in the same place, and he waits for the third.
        var going := global_transform.affine_inverse() * (p + v.normalized() * to.length() * .8)
        var where := (0 if going.x > 0. else 1) + (0 if going.y > 1.36 else 2)
        if randf() < (style.sees + minf(hurts[where] * .9, .5)) * (1. - .55 * worn) * smoothstep(0., .3, wind):
            answer = [where % 2, where < 2, SEES * randf_range(.7, 1.3)]

## What of him can be hit, the arms first: [name, one end, other end, how thick].
func body() -> Array:
    var j := body_.joints
    if j.is_empty() or not fighting():
        return []
    var k := body_.knuckles
    var out := [["arm", j.elbow_l, k[0], .052], ["arm", j.elbow_r, k[1], .052]]
    if level[0] > .7 and level[1] > .7 and state in [READY, RETURN]:
        out.append(["arm", k[0], k[1], .045]) # nothing goes through between them
    out.append_array([["arm", j.shoulder_l, j.elbow_l, .055], ["arm", j.shoulder_r, j.elbow_r, .055],
        ["head", j.head + Vector3.UP * .02, j.neck, .108], ["body", j.chest, j.belly, .158]])
    return out

## Yours met his arm.
func blocked(way: Vector3, hard: float) -> void:
    shaken[1] += _bent(way, 70. * hard)
    travel += Vector3(way.x, 0, way.z) * .25 * hard

func _bent(way: Vector3, much: float) -> Vector3:
    var w := global_basis.inverse() * way
    return Vector3(w.z, w.x * .8, -w.x) * much

## And here it landed on him. `where` as in _begin, but on his own left and right.
func hit(where: int, way: Vector3, hard: float) -> void:
    var head := where < 2
    var open := state in [WIND, STRIKE] or state == RETURN and heavy
    life -= (.082 if head else .058) * hard * (1.35 if open else 1.) / float(style.life)
    hurts[where] += .45 * hard
    if not head:
        wind = maxf(0., wind - .16 * hard)
    worn = clampf(1. - life, 0., 1.) * .9
    shaken[1] += _bent(way, (620. if head else 230.) * clampf(hard, .3, 1.2)) * (1. if head else Vector3(-1., .6, 1.))
    travel += Vector3(way.x, 0, way.z) * .9 * hard
    if life <= 0.:
        _fall(way)
        return
    # What stops him once does not stop him again at once.
    if hard > .55 and stung > 1.1 and not (state == WIND and heavy and hard < 1.):
        stung = 0.
        row = 1
        done = true
        _over(.09)
        _go(REEL)

## His own fist has met something of yours.
func landed(stopped: bool) -> void:
    done = true
    jammed = true
    if stopped and heavy:
        shaken[1] += Vector3(-60, 0, 0)

# ------------------------------------------------------------------ down

func _fall(way: Vector3) -> void:
    _go(DOWN)
    look.active = false
    # On his back, whichever way he was hit.
    var on := Vector3(way.x, 0, way.z)
    if on.length() > .1 and on.normalized().dot(-global_basis.z) > -.2:
        rotation.y = lerp_angle(rotation.y, atan2(-on.x, -on.z), .5)
    clips.speed_scale = 1.1
    clips.play("fall_back", .10)
    pit.won()

func _lie(delta: float) -> void:
    settle()
    # His legs go, and the rest of him with them.
    body_.influence = move_toward(body_.influence, 0., delta * 5.)
    if body_.influence <= 0. and body_.active:
        body_.active = false
        body_.standing = false
    if since > .95 and since < 9. and not done:
        done = true
        pit.thud(global_position)
    if since > 9.:
        # Up again, the way he went down.
        clips.speed_scale = 1.
        clips.play("fall_back", .2, -.72, true)
        _go(RISE)
        look.active = true
