extends Node3D
## The chest in the room at the inn. Take the ring on its lid and lift: when it is far enough up it goes the rest of the way
## by itself, and the book opens at what is in it. The lid falls shut when the book does. tools/inn_chest.py is what it is
## made of, and tools/rooms.py says where it stands.

const NEAR := .15 # how near a hand has to be to the ring
const LOST := .55 # and how far it may get from it
const STAPLE := Vector3(0, .030, .543) # what the ring hangs in, from the hinge
const FULL := deg_to_rad(82.) # how far the lid goes up,
const ENOUGH := deg_to_rad(50.) # and from where on by itself
const FALLS := 11. # how fast it falls, in turns of the lid

@export var world: Node3D
@export var doors: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var head: Node3D
@export var book: Node3D

var inside := {} # what lies in it
var lid: Node3D
var ring: MeshInstance3D
var shut := Basis.IDENTITY
var up := 0. # how far the lid is lifted
var speed := 0.
var hand := -1
var from := 0. # where the hand was when it took hold
var opens := false
var creaked := 0.
var near: Array[bool] = [false, false]

func _ready() -> void:
    process_priority = 12
    doors.went.connect(_went)

func _went(_where: String) -> void:
    _release()
    lid = null
    ring = null
    if doors.room and doors.room.places.get("chest") != null:
        lid = doors.room.get_node(doors.room.places.chest.lid as String)
        ring = doors._iron(doors.room)
        shut = lid.basis
        up = 0.
        speed = 0.
        opens = false

func _process(delta: float) -> void:
    if not lid:
        return
    if hand >= 0:
        if not carry.closed[hand] or carry.at(hand).distance_to(_staple()) > LOST:
            _release()
        else:
            up = lerpf(up, clampf(_way(hand) - from, 0., FULL), 1. - exp(-delta * 16.))
            speed = 0.
            if up > ENOUGH:
                _release()
                opens = true
    elif opens:
        up = move_toward(up, FULL, delta * lerpf(3.4, 1., up / FULL))
        if up == FULL:
            opens = false
            book.look_into(inside)
            if book.opened:
                _move()
                await book.closed
            speed = .4
    elif up > 0.:
        speed += FALLS * cos(up) * delta + delta * 2.
        up -= speed * delta
        if up <= 0.:
            up = 0.
            combat.noise.play("knock", lid.global_position, clampf(speed * .22, .15, .9), .62)
    else:
        _look()
    if up > creaked + .30:
        combat.noise.play("creak", lid.global_position, .22, .8)
        creaked = up
    creaked = minf(creaked, up)
    _move()

func _look() -> void:
    for i in 2:
        var can: bool = carry.seen[i] and carry.holds[i] == &"" and not doors.busy and carry.at(i).distance_to(ring.global_position) < NEAR
        if can and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = can
        if can and carry.just[i]:
            hand = i
            from = _way(i)
            creaked = 0.
            carry.holds[i] = &"chest"
            carry.buzz(i, .4, .05)
            combat.noise.play("grab", ring.global_position, .6)
            return

## How far up a hand is, seen from the hinge.
func _way(i: int) -> float:
    var p: Vector3 = (doors.room.global_basis * shut).inverse() * (carry.at(i) - lid.global_position)
    return atan2(p.y, maxf(p.z, .02) if p.y < .1 else p.z)

func _staple() -> Vector3:
    return lid.to_global(STAPLE)

func _release() -> void:
    if hand >= 0:
        carry.holds[hand] = &""
    hand = -1

func _move() -> void:
    lid.basis = shut * Basis(Vector3.RIGHT, -up)
    ring.visible = lid.global_position.distance_to(head.global_position) < doors.FETCH
    if not ring.visible:
        return
    # The ring hangs straight down, or towards the hand that has it.
    var top := _staple()
    var out: Vector3 = lid.global_basis.z if up < ENOUGH else -lid.global_basis.y
    var down := Vector3.DOWN
    if hand >= 0:
        down = (carry.at(hand) - top).normalized()
        # It cannot go through the lid.
        if down.dot(out) < .12:
            down = (down + out * (.12 - down.dot(out))).normalized()
    var side: Vector3 = lid.global_basis.x
    side = (side - down * side.dot(down)).normalized()
    ring.global_transform = Transform3D(Basis(side, -down, side.cross(-down)), top + down * doors.BIG)
    (ring.material_override as ShaderMaterial).set_shader_parameter("shade", world.light_at(top + Vector3.UP * .2))
    if hand >= 0:
        var frame := ring.global_basis
        var x := frame.y
        var y := frame.x * (1. if hand == 0 else -1.)
        combat.hold(hand, "ring", Transform3D(Basis(x, y, x.cross(y)), ring.global_position - frame.y * doors.BIG))
