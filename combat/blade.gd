extends RefCounted
## A sword that is pulled towards where a hand wants it, with only so much strength. What it hits can stop it, so it may
## not be where the hand is. The grip is the origin and the blade points along +Y, with its flat towards Z.

const Feel := preload("feel.gd")
const TIP := .885
const HEEL := .05 # where the blade starts

var at := Vector3.ZERO
var turn := Quaternion.IDENTITY
var speed := Vector3.ZERO
var spin := Vector3.ZERO
var goal := Transform3D.IDENTITY
var was := Transform3D.IDENTITY
var goal_turn := Quaternion.IDENTITY
var was_turn := Quaternion.IDENTITY
var wrist := Feel.WRIST_ONE
var hand := Feel.HAND_FORCE
var lead := Feel.LEAD
var strength := 1. # 0 is let go, 1 is all he has
var heft := 1. # how hard it is to move for whatever hits it
var arc := 0. # how far it has swung in this cut
var along := Vector3.UP # the way the blade points, kept up to date by `step`

func place(t: Transform3D) -> void:
    goal = t
    was = t
    goal_turn = t.basis.get_rotation_quaternion()
    was_turn = goal_turn
    at = t.origin
    turn = goal_turn
    along = turn * Vector3.UP
    speed = Vector3.ZERO
    spin = Vector3.ZERO

## Where the hand wants it at the end of this frame.
func aim(t: Transform3D) -> void:
    was = goal
    was_turn = goal_turn
    goal = t
    goal_turn = t.basis.get_rotation_quaternion()

func pose() -> Transform3D:
    return Transform3D(Basis(turn), at)

func point(y: float) -> Vector3:
    return at + along * y

func speed_at(p: Vector3) -> Vector3:
    return speed + spin.cross(p - at)

static func _turned(q: Quaternion) -> Vector3:
    if q.w < 0.:
        q = -q
    var v := Vector3(q.x, q.y, q.z)
    var s := v.length()
    return v * (2. * atan2(s, q.w) / s) if s > 1e-6 else v * 2.

## Move on by `h` seconds, `part` of the way through a frame of `delta` seconds.
func step(part: float, h: float, delta: float) -> void:
    var to := was.origin.lerp(goal.origin, part)
    var with := (goal.origin - was.origin) / delta * lead
    var w := Feel.HAND_PULL
    var next := (speed + (to - at) * (h * w * w) + with * (2. * w * h)) / (1. + 2. * w * h + w * w * h * h)
    speed += (next - speed).limit_length(hand * strength * h)
    at += speed * h
    w = Feel.TURN_PULL
    var off := _turned(was_turn.slerp(goal_turn, part) * turn.inverse())
    var follow := _turned(goal_turn * was_turn.inverse()) / delta * lead
    next = (spin + off * (h * w * w) + follow * (2. * w * h)) / (1. + 2. * w * h + w * w * h * h)
    var more := next - spin
    # Rolling it in the hand takes no strength. Swinging it does.
    var roll := along * more.dot(along)
    spin += roll + (more - roll).limit_length(wrist * strength * h)
    var angle := spin.length() * h
    if angle > 1e-6:
        turn = (Quaternion(spin / spin.length(), angle) * turn).normalized()
    along = turn * Vector3.UP
    var fast := (spin - along * spin.dot(along)).length()
    arc = arc + fast * h if fast > 4. else arc * exp(-h * 9.)

## How easily a push along `n` at `p` moves it.
func give(p: Vector3, n: Vector3) -> float:
    return (1. / Feel.MASS + (p - at).cross(n).length_squared() / Feel.INERTIA) / heft

func push(p: Vector3, much: Vector3) -> void:
    speed += much / (Feel.MASS * heft)
    spin += (p - at).cross(much) / (Feel.INERTIA * heft)

## Move it out of something, without giving it any speed.
func shift(p: Vector3, by: Vector3) -> void:
    var far := by.length()
    if far < 1e-6:
        return
    var n := by / far
    var much := n * (far / (give(p, n) * heft))
    at += much / Feel.MASS
    var tip := (p - at).cross(much) / Feel.INERTIA
    var angle := tip.length()
    if angle > 1e-6:
        turn = (Quaternion(tip / angle, minf(angle, .5)) * turn).normalized()
        along = turn * Vector3.UP
