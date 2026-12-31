extends RefCounted
## Everything there is to carry, and what the book says about it. A new thing needs a line here, a model in things/ and a
## drawing in book/drawn/, which tools/things.py and tools/book_art.py make.

const SORTS := ["Weapons", "Armour", "Food", "Herbs", "Misc"]

# `one` is its name when there is a single one. `note` is a line of its own at the foot of the page. For what lies in the
# hand: `grip` is how (player/hands/grips.gd), `solid` what it knocks against, boxes by size and balls by radius, each with
# where it is, and `shine` how much light it throws back. `eat` is in how many bites, what each does for your wounds and how wide it is, and
# `inside` its colour where it is bitten. `drink` and `rub` are what all of it does, and `leaves` what is left in the hand.
# `along` can be taken hold of anywhere along it. `ware` is of the better sort, with a shader of its own. `arm` is a sword, which combat/ looks after once it is in a hand.
const KINDS := {
    &"bow": {"name": "Hunting bow", "what": "Ash, with a linen string", "words": "Light to draw and quick to aim. It shakes at first, and settles as you get better.",
        "sort": "Weapons", "worth": 30, "note": ["Draw weight", "45 lb"]},
    &"arrows": {"name": "Arrows", "what": "Goose feather and iron", "words": "Reach over your shoulder for one, or take it from here.", "sort": "Weapons", "worth": 1},
    &"sword": {"name": "Practice sword", "what": "Ash wood and leather", "words": "Heavy enough to hurt, but it has no edge. The swordmaster has one just like it.", "sort": "Weapons", "worth": 8},
    &"messer": {"name": "War knives", "one": "War knife", "what": "Iron, with one sharp edge", "words": "As long as a sword, and made for two hands. There's rust on it, but it cuts.", "sort": "Weapons", "worth": 35, "arm": true,
        "grip": "sword", "solid": [[Vector3(.05, .85, .03), Vector3(0, .46, 0)], [Vector3(.19, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .24, .036), Vector3(0, -.09, 0)]], "shine": .4},
    &"arming": {"name": "Arming swords", "one": "Arming sword", "what": "Steel, with a leather grip", "words": "Light enough for one hand, with a good edge on both sides. Bohdan's own work.", "sort": "Weapons", "worth": 192, "arm": true,
        "grip": "sword", "solid": [[Vector3(.05, .85, .03), Vector3(0, .46, 0)], [Vector3(.22, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .20, .036), Vector3(0, -.05, 0)]], "shine": .5},
    &"old": {"name": "Old sword", "what": "Rusty iron with no tip", "words": "The edges are full of notches. Bohdan lent it to you.", "sort": "Weapons", "worth": 6, "arm": true,
        "grip": "sword", "solid": [[Vector3(.05, .82, .03), Vector3(0, .45, 0)], [Vector3(.22, .03, .03), Vector3(0, .064, 0)], [Vector3(.036, .20, .036), Vector3(0, -.05, 0)]], "shine": .3},
    &"iron": {"name": "Iron bars", "one": "Iron bar", "what": "Bar iron, ready for the forge", "words": "Heavy, with a smith's mark struck into one end. It belongs to Bohdan.", "sort": "Misc", "worth": 6, "along": true,
        "grip": "stick", "solid": [[Vector3(.038, .46, .022), Vector3.ZERO]], "shine": .12},
    &"shield": {"name": "Round shield", "what": "Painted oak with an iron boss", "words": "It stops anything, even a blow that goes straight through a sword. It hangs at your hip.", "sort": "Weapons", "worth": 20},
    &"torch": {"name": "Torches", "one": "Torch", "what": "Ash, linen and tar", "words": "Take it out and it burns. You can put it down and it goes on burning.", "sort": "Misc", "worth": 2,
        "grip": "stick", "solid": [[Vector3(.030, .40, .030), Vector3(0, .04, 0)], [Vector3(.060, .12, .060), Vector3(-.006, .30, 0)]], "shine": .04},
    &"apples": {"name": "Apples", "one": "Apple", "what": "From the orchard", "words": "Small and sweet. Eat one and you'll feel a little better.", "sort": "Food", "eat": [3, .03, .023], "inside": Color(.80, .72, .47), "note": ["When eaten", "helps a little"], "worth": 1,
        "grip": "ball", "solid": [[.036, Vector3.ZERO]], "shine": .30},
    &"loaf": {"name": "Rye loaf", "what": "Baked yesterday", "words": "Dark, heavy bread. It fills you up.", "sort": "Food", "eat": [6, .035, .033], "inside": Color(.42, .28, .15), "tint": Vector3(1.30, 1.03, .80), "note": ["When eaten", "helps a little"], "worth": 2,
        "grip": "loaf", "solid": [[Vector3(.10, .17, .058), Vector3.ZERO]], "shine": .06},
    &"flask": {"name": "Empty flask", "what": "Green glass and a cork", "words": "It holds about a cupful. Potions are kept in these.", "sort": "Misc", "worth": 3,
        "grip": "ball", "solid": [[Vector3(.062, .062, .062), Vector3(0, .003, 0)], [Vector3(.026, .05, .026), Vector3(0, .062, 0)]], "shine": 1.},
    &"herbs": {"name": "St John's wort", "what": "Picked in flower", "words": "Yellow flowers, good for cuts and burns. Marta uses a lot of it.", "sort": "Herbs", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.03, .15, .03), Vector3(0, -.01, 0)], [Vector3(.13, .08, .03), Vector3(0, .11, 0)]], "shine": .08},
    &"cheese": {"name": "Hard cheese", "what": "Sheep's milk, a year old", "words": "Strong and salty. It keeps for months.", "sort": "Food", "eat": [4, .045, .027], "inside": Color(.78, .64, .32), "note": ["When eaten", "helps a little"], "worth": 4,
        "grip": "loaf", "solid": [[Vector3(.07, .10, .05), Vector3.ZERO]], "shine": .10},
    &"sausage": {"name": "Smoked sausages", "one": "Smoked sausage", "what": "Pork, garlic and salt", "words": "Tomas makes them himself and smokes them over beech.", "sort": "Food", "eat": [3, .06, .024], "inside": Color(.55, .22, .15), "note": ["When eaten", "helps a little"], "worth": 3,
        "grip": "bunch", "solid": [[Vector3(.034, .10, .034), Vector3.ZERO], [Vector3(.05, .03, .03), Vector3(-.045, .055, 0)], [Vector3(.05, .03, .03), Vector3(-.045, -.055, 0)]], "shine": .30},
    &"bacon": {"name": "Smoked bacon", "what": "A piece off the side", "words": "Salted and smoked with the rind on. It keeps for weeks.", "sort": "Food", "eat": [4, .055, .028], "inside": Color(.60, .27, .20), "note": ["When eaten", "helps a little"], "worth": 5,
        "grip": "loaf", "solid": [[Vector3(.042, .16, .08), Vector3.ZERO]], "shine": .22},
    &"venison": {"name": "Venison", "what": "A joint of deer", "words": "It's fresh, so it won't keep long. Tomas buys it.", "sort": "Food", "worth": 8,
        "grip": "bunch", "solid": [[Vector3(.03, .12, .03), Vector3(0, -.01, 0)], [Vector3(.105, .19, .085), Vector3(0, .145, 0)]], "shine": .32},
    &"hide": {"name": "Deer hides", "one": "Deer hide", "what": "Raw, with the hair on", "words": "Rolled up and tied. Tomas buys these too.", "sort": "Misc", "worth": 12,
        "grip": "loaf", "solid": [[Vector3(.10, .34, .10), Vector3.ZERO]], "shine": .06},
    &"ale": {"name": "Mug of ale", "what": "Brewed in the back room", "words": "Thin brown ale from Dorota's cellar.", "sort": "Food", "drink": .06, "leaves": &"mug", "note": ["When drunk", "helps a little"], "worth": 2,
        "grip": "ball", "solid": [[Vector3(.08, .12, .08), Vector3(0, .022, 0)]], "shine": .12},
    &"mug": {"name": "Empty mugs", "one": "Empty mug", "what": "Turned wood with iron hoops", "words": "Dorota will take it back.", "sort": "Misc", "worth": 1,
        "grip": "ball", "solid": [[Vector3(.08, .11, .08), Vector3(0, .016, 0)]], "shine": .10},
    &"pelt": {"name": "Wolf pelts", "one": "Wolf pelt", "what": "Grey, with the thick winter hair on", "words": "Rolled up and tied. Tomas pays well for these.", "sort": "Misc", "worth": 20,
        "grip": "loaf", "solid": [[Vector3(.10, .34, .10), Vector3.ZERO]], "shine": .06},
    &"knife": {"name": "Small knife", "what": "Iron, with an ash handle", "words": "For bread, string and herbs. It takes a good edge.", "sort": "Weapons", "worth": 14,
        "grip": "stick", "solid": [[Vector3(.026, .22, .02), Vector3(0, .056, 0)]], "shine": .45},
    &"helmet": {"name": "Kettle hats", "one": "Kettle hat", "what": "Iron, with a wide brim", "words": "Iron, with a brim wide enough to turn a blow aside. You can take one more hit to the head.", "sort": "Armour", "worth": 28,
        "wear": &"head", "guards": {&"head": .45}},
    &"jerkin": {"name": "Leather jerkins", "one": "Leather jerkin", "what": "Thick cowhide, laced at the front", "words": "Thick cowhide, worn over your tunic. You can take one more hit to the body.", "sort": "Armour", "worth": 24,
        "wear": &"torso", "guards": {&"body": .28}},
    &"gloves": {"name": "Leather gloves", "what": "Cowhide, with long cuffs", "words": "The cuffs go halfway up your arms. Together with a jerkin they're good for one more hit.", "sort": "Armour", "worth": 8,
        "wear": &"hands", "guards": {&"body": .07}},
    &"tunic": {"name": "Wool tunic", "what": "Green wool over linen", "words": "What you were wearing when Bohdan found you. It won't stop a blade.", "sort": "Armour", "worth": 4, "wear": &"torso"},
    &"hose": {"name": "Wool hose", "what": "Brown wool", "words": "Warm, and mended at both knees.", "sort": "Armour", "worth": 3, "wear": &"legs"},
    &"boots": {"name": "Leather boots", "what": "Cowhide, up to the knee", "words": "Worn in, and still good for a lot of walking.", "sort": "Armour", "worth": 6, "wear": &"feet"},
    &"picks": {"name": "Lockpicks", "one": "Lockpick", "what": "Thin iron, bound with cord", "words": "Left hand: roll it until it hums, and hold it there. Right hand: tilt it up until it pulses, and wait for the click.", "sort": "Misc", "worth": 2,
        "shine": .3, "stays": true}, # they come to a hand by themselves, at a keyhole
    &"key": {"name": "Iron keys", "one": "Iron key", "what": "Iron, on a ring", "words": "It hung from the belt of one of the men by the lake. Hold it to the lock of their chest.", "sort": "Misc", "worth": 1,
        "grip": "bunch", "solid": [[Vector3(.030, .13, .008), Vector3(.004, .020, 0)]], "shine": .35, "tint": Vector3(1.8, 1.8, 1.8)},
    &"whetstone": {"name": "Whetstone", "what": "Grey slate on a cord", "words": "For putting an edge back on a blade.", "sort": "Misc", "worth": 5,
        "grip": "bunch", "solid": [[Vector3(.035, .14, .022), Vector3.ZERO]], "shine": .10},
    &"horseshoe": {"name": "Horseshoe", "what": "Lost on the north road", "words": "Worn thin on one side. Bohdan can use the iron.", "sort": "Misc", "worth": 3,
        "grip": "bunch", "solid": [[Vector3(.03, .12, .02), Vector3.ZERO], [Vector3(.11, .03, .02), Vector3(-.05, .06, 0)]], "shine": .30},
    &"salve": {"name": "Comfrey salve", "what": "Comfrey root in lard", "words": "A thick green paste for bruises and cuts. Rub it on your arm.", "sort": "Herbs", "rub": .30, "note": ["When used", "helps a bit"], "worth": 6,
        "grip": "ball", "solid": [[Vector3(.06, .06, .06), Vector3.ZERO]], "shine": .25},
    &"draught": {"name": "Poppy draught", "what": "Poppies and chamomile", "words": "It dulls the pain and helps you heal. Marta's recipe.", "sort": "Herbs", "drink": .65, "leaves": &"flask", "note": ["When drunk", "helps a lot"], "worth": 9,
        "grip": "ball", "solid": [[Vector3(.062, .062, .062), Vector3(0, .003, 0)], [Vector3(.026, .05, .026), Vector3(0, .062, 0)]], "shine": 1.},
    &"poppies": {"name": "Field poppies", "what": "Picked in the long grass", "words": "The seed heads are used for painkillers.", "sort": "Herbs", "worth": 2,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.17, .10, .05), Vector3(0, .19, 0)]], "shine": .06},
    &"chamomile": {"name": "Chamomile", "what": "Small, white and sweet", "words": "Good for the stomach, and for sleep.", "sort": "Herbs", "worth": 1,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.17, .10, .05), Vector3(0, .19, 0)]], "shine": .06},
    &"nettles": {"name": "Nettles", "what": "The young tops", "words": "They sting if you brush against them. Grip them firmly.", "sort": "Herbs", "worth": 1,
        "grip": "bunch", "solid": [[Vector3(.03, .16, .03), Vector3.ZERO], [Vector3(.18, .20, .08), Vector3(0, .20, 0)]], "shine": .10},
    # What stands about in houses: measured models with a paint of their own (tools/scans.py, tools/fine.py).
    &"jug": {"name": "Jugs", "one": "Jug", "what": "Brown glaze over red clay", "words": "Holds enough ale for three. It's empty.", "sort": "Misc", "worth": 4, "ware": true,
        "grip": "bunch", "solid": [[Vector3(.137, .177, .137), Vector3(.0578, -.0897, 0)], [Vector3(.101, .085, .071), Vector3(.0434, .0497, 0)]], "shine": .2},
    &"bottle": {"name": "Stoneware bottles", "one": "Stoneware bottle", "what": "Green glaze and a narrow neck", "words": "For oil or strong spirits. It's empty.", "sort": "Misc", "worth": 4, "ware": true,
        "grip": "bunch", "solid": [[Vector3(.12, .15, .12), Vector3(0, -.1227, 0)], [Vector3(.064, .092, .071), Vector3(0, .0059, .0025)]], "shine": .2},
    &"beaker": {"name": "Clay beakers", "one": "Clay beaker", "what": "Plain red clay", "words": "Cheap to make and easy to break. Every house has a few.", "sort": "Misc", "worth": 1, "ware": true,
        "grip": "ball", "solid": [[Vector3(.081, .085, .08), Vector3(0, .0045, 0)]], "shine": .2},
    &"tankard": {"name": "Pewter tankards", "one": "Pewter tankard", "what": "Pewter, dented and worn", "words": "Heavier than it looks. Pewter is worth something, even bent.", "sort": "Misc", "worth": 9, "ware": true,
        "grip": "bunch", "solid": [[Vector3(.129, .133, .096), Vector3(.0557, -.0255, 0)]], "shine": .2},
    &"goblet": {"name": "Goblets", "one": "Goblet", "what": "Pewter with a worked band", "words": "Made for wine and for guests with money.", "sort": "Misc", "worth": 14, "ware": true,
        "grip": "bunch", "solid": [[Vector3(.083, .081, .083), Vector3(0, -.0188, 0)], [Vector3(.085, .08, .085), Vector3(0, .0657, 0)]], "shine": .2},
    &"bowl": {"name": "Wooden bowls", "one": "Wooden bowl", "what": "Cut from a knot of maple", "words": "Light, and it doesn't burn your hands.", "sort": "Misc", "worth": 2, "ware": true,
        "grip": "loaf", "solid": [[Vector3(.135, .128, .076), Vector3(.0551, 0, .0047)]], "shine": .2},
    &"plate": {"name": "Wooden plates", "one": "Wooden plate", "what": "Carved round the rim", "words": "Somebody spent a few winter evenings on this.", "sort": "Misc", "worth": 3, "ware": true,
        "grip": "loaf", "solid": [[Vector3(.221, .22, .031), Vector3(.0816, 0, .002)]], "shine": .2},
    &"spoon": {"name": "Wooden spoons", "one": "Wooden spoon", "what": "Beech, dark from the pot", "words": "For stirring and for eating.", "sort": "Misc", "worth": 1, "ware": true,
        "grip": "stick", "solid": [[Vector3(.017, .157, .039), Vector3(0, .0391, .0063)], [Vector3(.021, .073, .072), Vector3(0, .1559, .0071)]], "shine": .2},
    &"board": {"name": "Bread boards", "one": "Bread board", "what": "Oak, cut all over", "words": "Years of knives have gone over it.", "sort": "Misc", "worth": 2, "ware": true,
        "grip": "loaf", "solid": [[Vector3(.327, .179, .029), Vector3(.1242, 0, 0)]], "shine": .2},
    &"onion": {"name": "Onions", "one": "Onion", "what": "Dry, with the skin on", "words": "They keep all winter. You can eat one raw if you have to.", "sort": "Food", "eat": [3, .02, .024], "inside": Color(.80, .76, .62), "note": ["When eaten", "helps a little"], "worth": 1, "ware": true,
        "grip": "ball", "solid": [[Vector3(.068, .083, .065), Vector3(0, .0082, 0)]], "shine": .2},
    &"pear": {"name": "Pears", "one": "Pear", "what": "Hard and green", "words": "Not quite ripe, but sweet enough.", "sort": "Food", "eat": [3, .03, .021], "inside": Color(.82, .78, .60), "note": ["When eaten", "helps a little"], "worth": 1, "ware": true,
        "grip": "ball", "solid": [[Vector3(.105, .054, .055), Vector3(0, 0, -.0011)]], "shine": .2},
    &"roll": {"name": "Bread rolls", "one": "Bread roll", "what": "Baked this morning", "words": "White flour, so it costs more than rye.", "sort": "Food", "eat": [4, .03, .029], "inside": Color(.72, .62, .44), "note": ["When eaten", "helps a little"], "worth": 2, "ware": true,
        "grip": "loaf", "solid": [[Vector3(.103, .109, .057), Vector3(0, 0, 0)]], "shine": .2},
    &"candlestick": {"name": "Candlesticks", "one": "Candlestick", "what": "Turned oak", "words": "There's a stub of tallow candle left in it.", "sort": "Misc", "worth": 3, "ware": true,
        "grip": "stick", "solid": [[Vector3(.092, .04, .094), Vector3(0, -.0682, 0)], [Vector3(.037, .165, .037), Vector3(0, .0384, 0)]], "shine": .2},
    &"crock": {"name": "Glazed crocks", "one": "Glazed crock", "what": "Yellow glaze over red clay", "words": "For lard, salt or pickled cabbage.", "sort": "Misc", "worth": 4, "ware": true,
        "grip": "loaf", "solid": [[Vector3(.131, .2, .131), Vector3(0, -.04, -.0565)]], "shine": .2},
    &"pan": {"name": "Copper pans", "one": "Copper pan", "what": "Beaten copper with a long handle", "words": "Worth a bit for the metal alone.", "sort": "Misc", "worth": 12, "ware": true,
        "grip": "stick", "solid": [[Vector3(.02, .28, .021), Vector3(0, .0572, 0)], [Vector3(.057, .211, .208), Vector3(.0143, .3049, 0)]], "shine": .2},
}
# What is in the bag to begin with.
const START := {&"torch": 2, &"apples": 3, &"loaf": 1, &"flask": 1, &"herbs": 1, &"picks": 8}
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
