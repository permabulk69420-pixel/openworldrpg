extends "res://people/person.gd"
## A man who fights with his fists. There are four places to hit him, and to be hit by him: the head and the body, each on
## the left and on the right. Each of his arms covers its own side, high or low, never both. What you go for again and again
## he covers, and then the other is open. While one arm strikes, its side is open too.

const Arms := preload("res://people/arms.gd")
enum {WAIT, READY, WIND, STRIKE, RETURN, REEL, DOWN, RISE}

# --- where he stands
const STAND_OFF := 1.12 # how far away he likes to be, from head to head
const HITS_AT := .87 # and from where he lands one
const TOO_CLOSE := .80
const LUNGE := .50 # how far he comes in with it. Be further back than that and he misses
const WALK := 1.15
const CIRCLE := .38
# --- his blows
const WIND_UP := .54 # drawing back the fist: what you read
const HANG := .07
const SWING := .20 # from there until it lands
const BACK := .34 # and until his hand covers him again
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

# Seen from himself: left is +x, forward is +z. `from` is where the fist is drawn back to, `by` what it goes past, `body` how
# hips and chest are turned, then and when it lands. They are for his left hand; for the right all of it is mirrored.
const BLOWS := {
    "straight": {"high": true, "from": Vector3(.25, 1.43, .02), "by": Vector3(.20, 1.46, .34), "way": Vector3(-.12, .02, 1), "elbow": Vector3(.7, -.8, -.2),
        "raise": [Vector3(3, 16, 0), Vector3(3, 22, 3)], "land": [Vector3(5, -20, 0), Vector3(10, -28, 0)]},
    "hook": {"high": true, "from": Vector3(.46, 1.40, .04), "by": Vector3(.56, 1.50, .42), "way": Vector3(-.92, .02, .40), "elbow": Vector3(1, .05, -.3),
        "raise": [Vector3(3, 20, 0), Vector3(2, 30, 5)], "land": [Vector3(5, -16, 0), Vector3(8, -30, -4)]},
    "ribs": {"high": false, "from": Vector3(.38, 1.02, -.04), "by": Vector3(.47, 1.00, .34), "way": Vector3(-.62, .12, .78), "elbow": Vector3(1, -.5, -.3),
        "raise": [Vector3(8, 14, 3), Vector3(14, 22, 8)], "land": [Vector3(10, -14, 0), Vector3(20, -22, 2)]},
}
const HIGH := {"at": Vector3(.108, 1.525, .30), "way": Vector3(-.20, .86, .48), "thumb": Vector3(-.45, .25, -.85), "elbow": Vector3(.45, -1, -.05)}
const LOW := {"at": Vector3(.150, 1.165, .31), "way": Vector3(-.42, .50, .76), "thumb": Vector3(-.55, .75, -.30), "elbow": Vector3(.75, -.85, -.35)}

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
var blow: Dictionary
var blow_name := ""
var row := 1
var opening := true
var heavy := false
var done := false # this blow has met something, or gone by
var from := Vector3.ZERO
var by := Vector3.ZERO
var aim := Vector3.ZERO
var rest := 1.
var lunge := 0.
var circle := 1.
var circle_for := 2.
var travel := Vector3.ZERO
var stung := 9.
var shaken := [Vector3.ZERO, Vector3.ZERO]
var body_now: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var at_now: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO] # his fists, seen from himself
var way_now: Array[Vector3] = [Vector3.UP, Vector3.UP]
var thumb_now: Array[Vector3] = [Vector3.BACK, Vector3.BACK]
var elbow_now: Array[Vector3] = [Vector3(.5, -1, 0), Vector3(-.5, -1, 0)]
var post := Vector3.ZERO # where he waits, and
var post_way := 0. # looks
var throat := AudioStreamPlayer3D.new()

func setup(name_: String, world_: Node3D, player_: Node3D) -> void:
    super(name_, world_, player_)
    hours = Vector2(-1., 25.)
    body_ = Arms.new()
    body_.ground = world.height_at
    body_.influence = 0.
    body_.active = false
    body_.stance = [Vector3(.03, 0, .21), Vector3(-.06, 0, -.20)]
    body_.toes = [4., -46.]
    skeleton.add_child(body_)
    skeleton.move_child(body_, look.get_index())
    throat.unit_size = 4.
    throat.max_distance = 30.
    throat.position.y = 1.6
    add_child(throat)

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
    for i in 2:
        at_now[i] = _mirror(HIGH.at, i)
        way_now[i] = _mirror(HIGH.way, i)
        thumb_now[i] = _mirror(HIGH.thumb, i)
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

static func _turned(v: Vector3, i: int) -> Vector3:
    return v if i == 0 else Vector3(v.x, -v.y, -v.z)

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
    var body: Array = [Vector3(3, -12, 0), Vector3(8 + 5. * tired, -4, 0)]
    var ease := 9.
    _guard(delta)
    var at: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
    var points: Array[Vector3] = [Vector3.UP, Vector3.UP]
    var thumbs: Array[Vector3] = [Vector3.BACK, Vector3.BACK]
    var elbows: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
    for i in 2:
        # The hands sink when he has no breath left, and sway a little all the time.
        at[i] = _mirror((LOW.at as Vector3).lerp(HIGH.at, level[i]), i) + Vector3(.010 * sin(since * 2.1 + i), .012 * sin(since * 2.9 + i * 2.) - .10 * tired, .014 * sin(since * 1.7 + i * 3.) + (.07 if i == 0 else 0.))
        points[i] = _mirror((LOW.way as Vector3).lerp(HIGH.way, level[i]), i)
        thumbs[i] = _mirror((LOW.thumb as Vector3).lerp(HIGH.thumb, level[i]), i)
        elbows[i] = _mirror((LOW.elbow as Vector3).lerp(HIGH.elbow, level[i]), i)
    var quick: Array[float] = [15., 15.]
    match state:
        READY:
            walk = _footwork(delta, far, way)
            _watch()
            rest -= delta * lerpf(1., .55, tired)
            if rest <= 0. and far < STAND_OFF + .40 and body_.influence > .95:
                _choose()
        WIND:
            var long := _wind_for()
            var k := smoothstep(0., long, since)
            at[hand] = _mirror(blow.from, hand)
            points[hand] = _mirror(blow.way, hand)
            thumbs[hand] = Vector3.UP
            elbows[hand] = _mirror(blow.elbow, hand)
            body = [_turned(blow.raise[0], hand), _turned(blow.raise[1], hand)]
            quick[hand] = lerpf(7., 15., k) if opening and not heavy else (8. if heavy else 20.)
            if heavy:
                at[hand] += Vector3(0, .06, -.14)
                body = [(body[0] as Vector3) * 1.4 + Vector3(-4, 0, 0), (body[1] as Vector3) * 1.45 + Vector3(-8, 0, 0)]
            ease = 5. if heavy else (8. if opening else 14.)
            walk = way * clampf((far - STAND_OFF + .10) * 2.6, -.6, 1.3)
            if since > long + (HANG * 1.8 if heavy else HANG):
                from = global_transform * at_now[hand]
                aim = _target(eyes)
                lunge = clampf(far - HITS_AT, 0., LUNGE + (.18 if heavy else 0.))
                done = false
                wind = maxf(0., wind - (1.8 if heavy else 1.) / float(style.lungs))
                _cry("heave", 3, -4.)
                _go(STRIKE)
        STRIKE:
            var long := SWING * (1.2 if heavy else 1.)
            if since < long * .45 and not heavy:
                aim = aim.lerp(_target(eyes), 1. - exp(-delta * 12.))
            var s := pow(clampf(since / long, 0., 1.35), 1.6)
            by = global_transform * _mirror(blow.by, hand)
            var over := aim + (aim - by).normalized() * .16 * maxf(0., s - 1.)
            var u := minf(s, 1.)
            var there := from.lerp(by, u).lerp(by.lerp(over, u), u)
            at[hand] = global_transform.affine_inverse() * there
            points[hand] = _mirror(blow.way, hand)
            thumbs[hand] = Vector3.UP
            elbows[hand] = _mirror(blow.elbow, hand)
            quick[hand] = 60.
            body = [_turned(blow.land[0], hand), _turned(blow.land[1], hand)]
            ease = 17.
            var on := clampf(since / long, 0., 1.)
            walk = way * lunge * 6. * on * (1. - on) / long
            travel = walk
            if not done and s > .72 and body_.influence > .9:
                pit.fists.meet(self)
            if since > long * 1.28:
                if not done:
                    done = true
                    pit.missed(body_.knuckles[hand])
                if not _next(far):
                    rest = randf_range(style.rest[0], style.rest[1])
                    _go(RETURN)
        RETURN:
            var long := (HEAVY_BACK if heavy else BACK) * lerpf(1., 1.6, tired)
            if heavy:
                # He has thrown himself after it and has to find his feet.
                body = [Vector3(12, -10, 0), Vector3(24, 0, 0)] if since < long * .6 else body
                at[0] += Vector3(.05, -.24, .05) * smoothstep(long, long * .4, since)
                at[1] += Vector3(-.05, -.24, .05) * smoothstep(long, long * .4, since)
            quick = [9., 9.]
            walk = Vector3.ZERO if heavy else _footwork(delta, far, way) * .6
            ease = 7.
            if since > long:
                heavy = false
                _go(READY)
        REEL:
            var k := smoothstep(REELS * .35, REELS, since)
            body = [Vector3(-5, -10, 0).lerp(body[0], k), Vector3(-14, -2, 0).lerp(body[1], k)]
            for i in 2:
                at[i] += _mirror(Vector3(.10, -.16, .02), i) * (1. - k)
            quick = [10., 10.]
            walk = -way * .9 * exp(-since * 4.)
            if since > REELS * lerpf(1., 1.5, worn):
                rest = randf_range(.25, .9)
                heavy = false
                # He has learnt something.
                covers = 0.
                _go(READY)
    _move(walk, delta)
    var soft := 1. - exp(-delta * ease)
    for i in 2:
        body_now[i] = body_now[i].lerp(body[i], soft)
        var e := 1. - exp(-delta * quick[i])
        at_now[i] = at_now[i].lerp(at[i], e)
        way_now[i] = way_now[i].lerp(points[i], e)
        thumb_now[i] = thumb_now[i].lerp(thumbs[i], e)
        elbow_now[i] = elbow_now[i].lerp(elbows[i], e)
    _shake(delta)
    _pose(tired)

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
    blow_name = "ribs" if where >= 2 else ("hook" if heavy or randf() < .45 else "straight")
    blow = BLOWS[blow_name]
    _go(WIND)
    if heavy:
        _cry("roar", 2, 1.)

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
        body_.fist[i] = global_transform * at_now[i]
        body_.points[i] = global_basis * way_now[i]
        body_.thumb[i] = global_basis * thumb_now[i]
    body_.elbow = elbow_now
    var b := body_now[0]
    var s := body_now[1]
    var puff := sin(Time.get_ticks_msec() * lerpf(.0022, .0062, maxf(tired, worn * .7))) * lerpf(.9, 3.2, tired)
    body_.pelvis = b + shaken[0] * .30
    body_.spine = s + shaken[0] * .8 + Vector3(puff, 0, 0)
    var chest := body_.pelvis + body_.spine
    # He keeps his chin down and his eyes on you, unless somebody has just moved his head for him.
    body_.head = Vector3(-(b.x + s.x) * .55, -chest.y, -(b.z + s.z) * .6) + shaken[0] * 1.15
    var deep := {WIND: -.095, STRIKE: -.12 if blow and blow.high else -.20, REEL: -.05}.get(state, -.075) as float
    body_.hip = body_.hip.lerp(Vector3(0, deep, {WIND: -.03, STRIKE: .09, REEL: -.08}.get(state, .01) as float), .16)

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
    if hard > .35:
        _cry("hurt", 4, -2.)
    # What stops him once does not stop him again at once.
    if hard > .55 and stung > 1.1 and not (state == WIND and heavy and hard < 1.):
        stung = 0.
        row = 1
        done = true
        _go(REEL)

## His own fist has met something of yours.
func landed(stopped: bool) -> void:
    done = true
    if stopped and heavy:
        shaken[1] += Vector3(-60, 0, 0)

func _cry(what: String, many: int, loud := 0.) -> void:
    throat.stream = load("res://people/sound/%s_%d.wav" % [what, randi() % many])
    throat.pitch_scale = randf_range(.86, .96)
    throat.volume_db = loud
    throat.play()

# ------------------------------------------------------------------ down

func _fall(way: Vector3) -> void:
    _go(DOWN)
    _cry("dies", 3)
    body_.active = false
    body_.standing = false
    look.active = false
    # On his back, whichever way he was hit.
    var on := Vector3(way.x, 0, way.z)
    if on.length() > .1 and on.normalized().dot(-global_basis.z) > -.2:
        rotation.y = lerp_angle(rotation.y, atan2(-on.x, -on.z), .5)
    clips.speed_scale = 1.1
    clips.play("fall_back", .10)
    pit.won()

func _lie(_delta: float) -> void:
    settle()
    if since > .95 and since < 9. and not done:
        done = true
        pit.thud(global_position)
    if since > 9.:
        # Up again, the way he went down.
        clips.speed_scale = 1.
        clips.play("fall_back", .2, -.72, true)
        _go(RISE)
        look.active = true
