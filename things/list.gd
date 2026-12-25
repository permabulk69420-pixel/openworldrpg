extends RefCounted
## Everything there is to carry, and what the book says about it. A new thing needs a line here, a model in things/ and a
## drawing in book/drawn/, which tools/things.py and tools/book_art.py make.

const SORTS := ["Arms", "Food", "Craft", "Papers"]

# `one` is its name when there is a single one. `note` is a line of its own at the foot of the page. For what lies in the
# hand: `grip` is how (player/hands/grips.gd), `solid` what it knocks against, boxes by size and balls by radius, each with
# where it is, and `shine` how much light it throws back. `eat` is in how many bites, what each does for your wounds and how wide it is, and
# `inside` its colour where it is bitten. `drink` and `rub` are what all of it does, and `leaves` what is left in the hand.
# `arm` is a sword, which combat/ looks after once it is in a hand.
const KINDS := {
    &"bow": {"name": "Hunting bow", "what": "Ash, with a linen string", "words": "Light to draw and quick to aim. It shakes at first, and settles as you get better.",
        "sort": "Arms", "worth": 30, "note": ["Draw weight", "45 lb"]},
    &"arrows": {"name": "Arrows", "what": "Goose feather and iron", "words": "Reach over your shoulder for one, or take it from here.", "sort": "Arms", "worth": 1},
    &"sword": {"name": "Practice sword", "what": "Ash wood and leather", "words": "Heavy enough to hurt, but it has no edge. The swordmaster has one just like it.", "sort": "Arms", "worth": 8},
    &"messer": {"name": "War knives", "one": "War knife", "what": "Iron, with one sharp edge", "words": "As long as a sword, and made for two hands. There's rust on it, but it cuts.", "sort": "Arms", "worth": 35, "arm": true,
        "grip": "sword", "solid": [[Vector3(.05, .85, .03), Vector3(0, .46, 0)], [Vector3(.19, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .24, .036), Vector3(0, -.09, 0)]], "shine": .4},
    &"arming": {"name": "Arming swords", "one": "Arming sword", "what": "Steel, with a leather grip", "words": "Light enough for one hand, with a good edge on both sides. Bohdan's own work.", "sort": "Arms", "worth": 48, "arm": true,
        "grip": "sword", "solid": [[Vector3(.05, .85, .03), Vector3(0, .46, 0)], [Vector3(.22, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .20, .036), Vector3(0, -.05, 0)]], "shine": .5},
    &"shield": {"name": "Round shield", "what": "Painted oak with an iron boss", "words": "It stops anything, even a blow that goes straight through a sword. It hangs at your hip.", "sort": "Arms", "worth": 20},
    &"torch": {"name": "Torches", "one": "Torch", "what": "Ash, linen and tar", "words": "Take it out and it burns. You can put it down and it goes on burning.", "sort": "Craft", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.030, .40, .030), Vector3(0, .04, 0)], [Vector3(.060, .12, .060), Vector3(-.006, .30, 0)]], "shine": .04},
    &"apples": {"name": "Apples", "one": "Apple", "what": "From the orchard", "words": "Small and sweet. Eat one and you'll feel a little better.", "sort": "Food", "eat": [3, .03, .023], "inside": Color(.80, .72, .47), "note": ["When eaten", "helps a little"], "worth": 1,
        "grip": "ball", "solid": [[.036, Vector3.ZERO]], "shine": .30},
    &"loaf": {"name": "Rye loaf", "what": "Baked yesterday", "words": "Dark, heavy bread. It fills you up.", "sort": "Food", "eat": [6, .035, .033], "inside": Color(.42, .28, .15), "note": ["When eaten", "helps a little"], "worth": 2,
        "grip": "loaf", "solid": [[Vector3(.10, .17, .058), Vector3.ZERO]], "shine": .06},
    &"flask": {"name": "Empty flask", "what": "Green glass and a cork", "words": "It holds about a cupful. Potions are kept in these.", "sort": "Craft", "worth": 3,
        "grip": "ball", "solid": [[Vector3(.062, .062, .062), Vector3(0, .003, 0)], [Vector3(.026, .05, .026), Vector3(0, .062, 0)]], "shine": 1.},
    &"herbs": {"name": "St John's wort", "what": "Picked in flower", "words": "Yellow flowers, good for cuts and burns. Marta uses a lot of it.", "sort": "Craft", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.03, .15, .03), Vector3(0, -.01, 0)], [Vector3(.13, .08, .03), Vector3(0, .11, 0)]], "shine": .08},
    &"cheese": {"name": "Hard cheese", "what": "Sheep's milk, a year old", "words": "Strong and salty. It keeps for months.", "sort": "Food", "eat": [4, .045, .027], "inside": Color(.78, .64, .32), "note": ["When eaten", "helps a little"], "worth": 4,
        "grip": "loaf", "solid": [[Vector3(.07, .10, .05), Vector3.ZERO]], "shine": .10},
    &"sausage": {"name": "Smoked sausages", "one": "Smoked sausage", "what": "Pork, garlic and salt", "words": "Radek makes them himself and smokes them over beech.", "sort": "Food", "eat": [3, .06, .024], "inside": Color(.55, .22, .15), "note": ["When eaten", "helps a little"], "worth": 3,
        "grip": "bunch", "solid": [[Vector3(.034, .10, .034), Vector3.ZERO], [Vector3(.05, .03, .03), Vector3(-.045, .055, 0)], [Vector3(.05, .03, .03), Vector3(-.045, -.055, 0)]], "shine": .30},
    &"bacon": {"name": "Smoked bacon", "what": "A piece off the side", "words": "Salted and smoked with the rind on. It keeps for weeks.", "sort": "Food", "eat": [4, .055, .028], "inside": Color(.60, .27, .20), "note": ["When eaten", "helps a little"], "worth": 5,
        "grip": "loaf", "solid": [[Vector3(.042, .16, .08), Vector3.ZERO]], "shine": .22},
    &"venison": {"name": "Venison", "what": "A joint of deer", "words": "It's fresh, so it won't keep long. Radek buys it.", "sort": "Food", "worth": 8,
        "grip": "bunch", "solid": [[Vector3(.03, .12, .03), Vector3(0, -.01, 0)], [Vector3(.105, .19, .085), Vector3(0, .145, 0)]], "shine": .32},
    &"hide": {"name": "Deer hides", "one": "Deer hide", "what": "Raw, with the hair on", "words": "Rolled up and tied. Radek buys these too.", "sort": "Craft", "worth": 12,
        "grip": "loaf", "solid": [[Vector3(.10, .34, .10), Vector3.ZERO]], "shine": .06},
    &"ale": {"name": "Mug of ale", "what": "Brewed in the back room", "words": "Thin brown ale from Dorota's cellar.", "sort": "Food", "drink": .06, "leaves": &"mug", "note": ["When drunk", "helps a little"], "worth": 2,
        "grip": "ball", "solid": [[Vector3(.08, .12, .08), Vector3(0, .022, 0)]], "shine": .12},
    &"mug": {"name": "Empty mugs", "one": "Empty mug", "what": "Turned wood with iron hoops", "words": "Dorota will take it back.", "sort": "Craft", "worth": 1,
        "grip": "ball", "solid": [[Vector3(.08, .11, .08), Vector3(0, .016, 0)]], "shine": .10},
    &"pelt": {"name": "Wolf pelts", "one": "Wolf pelt", "what": "Grey, with the thick winter hair on", "words": "Rolled up and tied. Radek pays well for these.", "sort": "Craft", "worth": 20,
        "grip": "loaf", "solid": [[Vector3(.10, .34, .10), Vector3.ZERO]], "shine": .06},
    &"knife": {"name": "Small knife", "what": "Iron, with an ash handle", "words": "For bread, string and herbs. It takes a good edge.", "sort": "Arms", "worth": 14,
        "grip": "bunch", "solid": [[Vector3(.026, .22, .02), Vector3(0, .056, 0)]], "shine": .45},
    &"whetstone": {"name": "Whetstone", "what": "Grey slate on a cord", "words": "For putting an edge back on a blade.", "sort": "Craft", "worth": 5,
        "grip": "bunch", "solid": [[Vector3(.035, .14, .022), Vector3.ZERO]], "shine": .10},
    &"horseshoe": {"name": "Horseshoe", "what": "Lost on the north road", "words": "Worn thin on one side. Bohdan can use the iron.", "sort": "Craft", "worth": 3,
        "grip": "bunch", "solid": [[Vector3(.03, .12, .02), Vector3.ZERO], [Vector3(.11, .03, .02), Vector3(-.05, .06, 0)]], "shine": .30},
    &"salve": {"name": "Comfrey salve", "what": "Comfrey root in lard", "words": "A thick green paste for bruises and cuts. Rub it on your arm.", "sort": "Craft", "rub": .30, "note": ["When used", "helps a bit"], "worth": 6,
        "grip": "ball", "solid": [[Vector3(.06, .06, .06), Vector3.ZERO]], "shine": .25},
    &"draught": {"name": "Poppy draught", "what": "Poppies and chamomile", "words": "It dulls the pain and helps you heal. Marta's recipe.", "sort": "Craft", "drink": .65, "leaves": &"flask", "note": ["When drunk", "helps a lot"], "worth": 9,
        "grip": "ball", "solid": [[Vector3(.062, .062, .062), Vector3(0, .003, 0)], [Vector3(.026, .05, .026), Vector3(0, .062, 0)]], "shine": 1.},
    &"poppies": {"name": "Field poppies", "what": "Picked in the long grass", "words": "The seed heads are used for painkillers.", "sort": "Craft", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.17, .10, .05), Vector3(0, .19, 0)]], "shine": .06},
    &"chamomile": {"name": "Chamomile", "what": "Small, white and sweet", "words": "Good for the stomach, and for sleep.", "sort": "Craft", "worth": 1,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.17, .10, .05), Vector3(0, .19, 0)]], "shine": .06},
    &"nettles": {"name": "Nettles", "what": "The young tops", "words": "They sting if you brush against them. Grip them firmly.", "sort": "Craft", "worth": 1,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.18, .20, .08), Vector3(0, .20, 0)]], "shine": .10},
}
# What is in the bag to begin with.
const START := {&"torch": 2, &"apples": 3, &"loaf": 1, &"flask": 1, &"herbs": 1}
const COINS := 15
# What grows about that is worth picking: the plant, and what one has then.
const GROWS := {"flowers_a": &"chamomile", "flowers_b": &"poppies", "nettles": &"nettles", "herbs": &"herbs"}

## What it costs to buy one, and what one gets for it.
static func price(kind: StringName) -> int:
    return KINDS[kind].worth + ceili(KINDS[kind].worth * .25)

static func gets(kind: StringName) -> int:
    return maxi(1, floori(KINDS[kind].worth * .7))

static func named(kind: StringName, many: int) -> String:
    var k: Dictionary = KINDS[kind]
    if many == 1 and k.has("one"):
        return k.one
    return "%s, %d" % [k.name, many] if many > 1 else k.name
