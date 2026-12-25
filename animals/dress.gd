extends Node3D
## Taking a deer apart, or a wolf. Hold a knife to him where he lies and draw it over him: first the hide comes off, and then
## the meat, a piece at a time. What comes off lies there to be picked up. What there is on each he says himself, in GIVES.

const SOUNDS := .15 # metres from one sound of cutting to the next

@export var wild: Node3D
@export var things: Node3D
@export var carry: Node3D
@export var combat: Node3D

var was: Array[Vector3] = [Vector3.INF, Vector3.INF] # where the blade was, seen from him
var since := 0.

func _ready() -> void:
    process_priority = 12 # after the hands have what they hold

func _process(delta: float) -> void:
    for i in 2:
        var knife: Node3D = things.held(i, &"knife")
        var s: Node3D = _under(knife) if knife else null
        if not s:
            was[i] = Vector3.INF
            continue
        var at: Vector3 = s.global_transform.affine_inverse() * (knife.global_transform * Vector3(0, .12, 0))
        if was[i] != Vector3.INF:
            _cut(s, i, minf(at.distance_to(was[i]), 3. * delta), knife.global_transform * Vector3(0, .12, 0))
        was[i] = at

## The one that lies dead under the blade and still has something on him.
func _under(knife: Node3D) -> Node3D:
    var a := knife.global_transform * Vector3(0, .055, 0)
    var b := knife.global_transform * Vector3(0, .168, 0)
    for s: Node3D in wild.all + wild.wolves:
        if s.state != s.DOWN or s.fell < 1.4 or s.taken >= s.GIVES.size() or s.global_position.distance_squared_to(a) > 4.:
            continue
        for part: Array in s.body():
            if part[0] in ["head"] or part[3] < .05 * s.size:
                continue
            var c := Geometry3D.get_closest_points_between_segments(a, b, part[1], part[2])
            if c[0].distance_to(c[1]) < part[3] + .035:
                return s
    return null

func _cut(s: Node3D, i: int, far: float, at: Vector3) -> void:
    if far < .0004:
        return
    s.cut += far
    since += far
    carry.buzz(i, clampf(far * 14., .06, .35), .02)
    if since > SOUNDS:
        since = 0.
        combat.noise.play("cut", at, .8)
    var piece: Array = s.GIVES[s.taken]
    if s.taken == 0:
        s.skinned(clampf(s.cut / piece[1], 0., 1.))
    if s.cut >= piece[1]:
        _off(s, piece[0], at, i)
        s.spent(float(s.taken - 1) / maxi(1, s.GIVES.size() - 1))
        if s.taken >= s.GIVES.size():
            was[i] = Vector3.INF

func _off(s: Node3D, kind: StringName, at: Vector3, i: int) -> void:
    s.cut = 0.
    s.taken += 1
    carry.buzz(i, .6, .08)
    combat.noise.play("cut", at, 1., .7)
    # It slides off towards whoever cuts.
    var to: Vector3 = things.head.global_position - at
    to.y = 0.
    to = to.normalized()
    things.leave(kind, Transform3D(Basis(Vector3.UP, atan2(to.x, to.z)) * Basis(Vector3.BACK, PI / 2.), at + Vector3.UP * .16 + to * .10), to * .7 + Vector3.UP * .5)
