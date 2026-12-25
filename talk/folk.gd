extends RefCounted
## Who can be talked to, and what they have to say. A line starts with what the player can pick; then comes what happens:
## words that are answered, or one of `trade`, `bed` and `bye`. The words will be spoken one day; for now they are read.

const FOLK := {
    "herbalist": {
        "name": "Marta",
        "hello": ["Mind the jars. What ails you?", "Shut the door, the damp gets in the sage."],
        "says": [["Show me what you have.", "trade"],
            ["What would you buy?", "Poppies, chamomile, nettles, St John's wort. It all grows out there for nothing, and my knees don't."],
            ["Can I use your bench?", "If you wipe it after. The book's open at poppy draught, so start with that."],
            ["Goodbye.", "bye"]],
        "sells": {&"salve": 3, &"draught": 2, &"flask": 5, &"herbs": 4, &"chamomile": 3},
        "buys": [&"poppies", &"chamomile", &"nettles", &"herbs", &"flask", &"salve", &"draught"],
        "clips": ["listen", "talk"],
    },
    "innkeeper": {
        "name": "Dorota",
        "hello": ["Sit down, if you can find a stool that stands.", "There's ale, and there's more ale."],
        "says": [["What is there to eat and drink?", "trade"], ["I need a bed for the night. (4)", "bed"],
            ["Any news?", "Marta at the herb shop is paying for flowers. For flowers! And the smith's in a mood again."], ["Goodbye.", "bye"]],
        "sells": {&"torch": 4, &"ale": 9, &"loaf": 4, &"cheese": 2, &"apples": 6},
        "buys": [&"apples", &"loaf", &"cheese", &"herbs", &"chamomile"],
        "clips": ["lean", "lean"],
    },
    "smith": {
        "name": "Bohdan",
        "hello": ["Talk loud. I've been at this since the cock crew.", "If it's a horse, it waits its turn."],
        "says": [["Show me what you have.", "trade"], ["What are you making?", "Nails. It's always nails. Nobody ever wants a sword on a Tuesday."], ["Goodbye.", "bye"]],
        "sells": {&"knife": 2, &"whetstone": 3, &"horseshoe": 4},
        "buys": [&"knife", &"whetstone", &"horseshoe"],
        "clips": ["idle", "idle"],
    },
}
const BED := 4 # what a night costs
const WAKES := 6.8 # and when it is over
