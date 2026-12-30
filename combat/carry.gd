extends Node3D
## What each hand holds, and where the rest is carried: a sword at either hip, the bow and the quiver on the back.
## The body is guessed from the head. It turns with it, but lets it look about.

const Feel := preload("feel.gd")
const LOOK := .75 # how far the head turns before the body has to come along

@export var hands: Node3D
@export var head: Node3D

var controllers: Array[XRController3D]
var holds: Array[StringName] = [&"", &""]
var closed: Array[bool] = [false, false]
var just: Array[bool] = [false, false] # closed in this frame
var seen: Array[bool] = [false, false]
var reins: Array[bool] = [false, false] # on a horse, and the hand is where the reins are: they come first
var fists := false # a closed hand is a fist, and takes hold of nothing
var beside := false # there is somebody who could be hit, so it had better look like one
var yaw := NAN # which way the body faces, in the space the player walks round in

func _ready() -> void:
    process_priority = 5
    controllers = hands.controllers

func _process(delta: float) -> void:
    for i in 2:
        var grip := controllers[i].get_float(&"grip")
        var now := grip > (.35 if closed[i] else .6)
        just[i] = now and not closed[i] and not fists
        closed[i] = now
        seen[i] = hands.hands[i].visible
    hands.fists = fists or beside
    for i in 2:
        if holds[i] == &"":
            hands.grasp[i] = {}
        hands.level[i] = holds[i] == &"arrow"
    var way := -head.basis.z
    # Looking straight down, the top of the head shows which way it faces.
    if Vector2(way.x, way.z).length() < .35:
        way = head.basis.y * (1. if way.y < 0. else -1.)
    var to := atan2(-way.x, -way.z)
    if is_nan(yaw):
        yaw = to
    var off := angle_difference(yaw, to)
    yaw += off - clampf(off, -LOOK, LOOK)
    yaw += angle_difference(yaw, to) * (1. - exp(-delta * .9))

func at(i: int) -> Vector3:
    return controllers[i].global_position

func buzz(i: int, much: float, long: float) -> void:
    controllers[i].trigger_haptic_pulse(&"haptic", 0., much, long, 0.)

## Upright at the neck, looking the way the body does (along -z).
func trunk() -> Transform3D:
    var up: Node3D = head.get_parent()
    var neck := head.transform * Vector3(0, -.09, .09)
    return up.global_transform * Transform3D(Basis(Vector3.UP, yaw), neck)

## Is this hand over a shoulder? Either the way the body faces or the way the head does will do.
func over_shoulder(i: int) -> bool:
    var body := trunk()
    var look := Vector3(-head.global_basis.z.x, 0, -head.global_basis.z.z)
    var p := at(i) - body.origin
    if p.y < -.30 or p.y > .45 or Vector2(p.x, p.z).length() > .55:
        return false
    if p.dot(-body.basis.z) < Feel.BEHIND:
        return true
    return look.length() > .3 and p.dot(look.normalized()) < Feel.BEHIND

func _hip_spot(side: int) -> Vector3:
    var t := trunk()
    return Vector3(t.origin.x, head.global_position.y - Feel.HIP_DOWN, t.origin.z) + t.basis.x * Feel.HIP_OUT * (1. if side else -1.)

## Which hip this hand is at: 0 left, 1 right, -1 neither.
func at_hip(i: int, wide := Feel.HIP_WIDE, tall := Feel.HIP_TALL) -> int:
    var best := -1
    var near := wide
    for side in 2:
        var p := at(i) - _hip_spot(side)
        var out := Vector2(p.x, p.z).length()
        if absf(p.y) < tall and out < near:
            near = out
            best = side
    return best

## How a sword hangs there: the grip to the front, the blade down and back.
func at_side(side: int) -> Transform3D:
    var t := trunk()
    var out := 1. if side else -1.
    var y := t.basis * Vector3(.10 * out, -.80, .55).normalized()
    var x := t.basis * Vector3(0, .55, .80)
    x = (x - y * x.dot(y)).normalized()
    return Transform3D(Basis(x, y, x.cross(y)), _hip_spot(side) + t.basis * Vector3(.05 * out, .10, -.08))

## Across the back, for the bow, with its string away from the body.
func on_back() -> Transform3D:
    var t := trunk()
    return t * Transform3D(Basis(Vector3.BACK, .55), Vector3(0, -.32, .30))

## Its mouth is behind the shoulder of the hand that draws: `side` is 1 for the right and -1 for the left.
func quiver(side: float) -> Transform3D:
    var t := trunk()
    return t * Transform3D(Basis(Vector3.BACK, -.32 * side) * Basis(Vector3.RIGHT, .10), Vector3(.13 * side, -.10, .27))
