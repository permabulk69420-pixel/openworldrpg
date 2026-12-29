extends Node
## What you have on. Each thing that can be worn says where (`wear`) and what it spares you (`guards`) in things/list.gd. What
## is not on lies in the bag with everything else. The armour page of the book puts things on and takes them off.

const List := preload("res://things/list.gd")
const Life := preload("life.gd")
const SLOTS := [&"head", &"neck", &"torso", &"hands", &"legs", &"wrist", &"feet"]
const OWN := {&"torso": &"tunic", &"legs": &"hose", &"feet": &"boots"} # what you came in. Something is always worn there

@export var things: Node3D
@export var hands: Node3D
@export var body: Node3D

var on := OWN.duplicate()
signal changed

func _ready() -> void:
    _show()

func has_on(kind: StringName) -> bool:
    return kind in on.values()

## Out of the bag, and what was there goes into it.
func put_on(kind: StringName) -> void:
    var slot: StringName = List.KINDS[kind].wear
    if things.bag.get(kind, 0) < 1:
        return
    if on.has(slot):
        things.bag[on[slot]] = things.bag.get(on[slot], 0) + 1
    things.bag[kind] -= 1
    on[slot] = kind
    _show()

## False if there is nothing to wear instead.
func take_off(slot: StringName) -> bool:
    var kind: StringName = on.get(slot, &"")
    var instead: StringName = OWN.get(slot, &"")
    if kind == &"" or kind == instead or (instead != &"" and things.bag.get(instead, 0) < 1):
        return false
    if instead != &"":
        put_on(instead)
        return true
    things.bag[kind] = things.bag.get(kind, 0) + 1
    on.erase(slot)
    _show()
    return true

## How much of a blow to the `head` or the `body` still gets through.
func leaves(where: StringName) -> float:
    var much := 1.
    for kind: StringName in on.values():
        much -= List.KINDS[kind].get("guards", {}).get(where, 0.)
    return maxf(much, .1)

## How many good ones you can take there. The last of them is the end of it.
func stands(where: StringName) -> int:
    return ceili(1. / ((Life.HEAD if where == &"head" else Life.BODY) * leaves(where)) - .001)

func _show() -> void:
    body.dress(on.values())
    hands.glove(on.has(&"hands"))
    things.changed.emit()
    changed.emit()
