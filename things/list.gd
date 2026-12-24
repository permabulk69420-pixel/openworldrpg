extends RefCounted
## Everything there is to carry, and what the book says about it. A new thing needs a line here, a model in things/ and a
## drawing in book/drawn/, which tools/things.py and tools/book_art.py make.

const SORTS := ["Arms", "Food", "Craft", "Papers"]

# `one` is its name when there is a single one. `note` is a line of its own at the foot of the page. For what lies in the
# hand: `grip` is how (player/hands/grips.gd), `solid` what it knocks against, boxes by size and balls by radius, each with
# where it is, and `shine` how much light it throws back.
const KINDS := {
    &"bow": {"name": "Hunting bow", "what": "Ash, with a linen string", "words": "Light to draw and quick to aim. It shakes at first, and settles as you get better.",
        "sort": "Arms", "worth": 30, "note": ["Draw weight", "45 lb"]},
    &"arrows": {"name": "Arrows", "what": "Goose feather and iron", "words": "Reach over your shoulder for one, or take it from here.", "sort": "Arms", "worth": 1},
    &"sword": {"name": "Practice sword", "what": "Ash wood and leather", "words": "Made for bruises, not for blood. The swordmaster has one just like it.", "sort": "Arms", "worth": 8},
    &"apples": {"name": "Apples", "one": "Apple", "what": "From the orchard", "words": "Small, sweet and a bit knocked about.", "sort": "Food", "worth": 1,
        "grip": "ball", "solid": [[.036, Vector3.ZERO]], "shine": .30},
    &"loaf": {"name": "Rye loaf", "what": "Baked yesterday", "words": "Dark and heavy, with a crust you could knock on.", "sort": "Food", "worth": 2,
        "grip": "loaf", "solid": [[Vector3(.10, .17, .058), Vector3.ZERO]], "shine": .06},
    &"flask": {"name": "Empty flask", "what": "Green glass and a cork", "words": "It holds about a cupful. There is nothing in it.", "sort": "Craft", "worth": 3,
        "grip": "ball", "solid": [[Vector3(.062, .062, .062), Vector3(0, .003, 0)], [Vector3(.026, .05, .026), Vector3(0, .062, 0)]], "shine": 1.},
    &"herbs": {"name": "St John's wort", "what": "Picked in flower", "words": "Yellow flowers that stain your fingers red.", "sort": "Craft", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.03, .15, .03), Vector3(0, -.01, 0)], [Vector3(.13, .08, .03), Vector3(0, .11, 0)]], "shine": .08},
}
# What is in the bag to begin with.
const START := {&"apples": 3, &"loaf": 1, &"flask": 1, &"herbs": 1}

static func named(kind: StringName, many: int) -> String:
    var k: Dictionary = KINDS[kind]
    if many == 1 and k.has("one"):
        return k.one
    return "%s, %d" % [k.name, many] if many > 1 else k.name
