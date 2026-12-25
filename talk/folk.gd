extends RefCounted
## Who can be talked to, and what they have to say. Everything they say is spoken: after changing a line run
## tools/speech.py. Each thing the player can say is a list: his words, then what happens, and sometimes more:
##     ["Words", "The answer"]                     they answer
##     ["Words", "The answer", [...]]              and there are other things to say about it; "back" leads out again
##     ["Words", "The answer", "bye"]              and that is the end of it
##     ["Words", "trade"], "bed", "back" or "bye"  something is done, and nothing said
## `first` is what they say the first time, `hello` any other time.

const FOLK := {
    # Upstairs, on the first morning.
    "waking": {
        "name": "Dorota",
        "speaks": "innkeeper",
        "first": "You're awake. I'm Dorota, this is my inn. Somebody attacked you last night, and Bohdan found you by the side of the road. You're welcome to stay here for a few nights, until you're feeling better.",
        "hello": ["Anything else?"],
        "says": [["Where am I?", "This is Brodek. Just a little farming town. Not much happens here, usually."],
            ["What's around here?", "Marta has the potion shop, Bohdan's the blacksmith, and Radek's the butcher. And there's me, if you want a meal or a bed."],
            ["Who's Bohdan?", "Our blacksmith. He's at the smithy, out the front door and left."],
            ["I'll get up.", "bye"]],
        "clips": ["idle", "idle"],
    },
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
        "says": [["Show me what you have.", "trade"],
            ["What are you making?", "Nails. It's always nails. Nobody ever wants a sword on a Tuesday."], ["Goodbye.", "bye"]],
        "sells": {&"knife": 2, &"whetstone": 3, &"horseshoe": 4},
        "buys": [&"knife", &"whetstone", &"horseshoe"],
        "clips": ["idle", "idle"],
    },
}
# Said by the game itself, whatever has been asked.
const MORE := {
    "innkeeper": ["You're short, and I don't do beds on trust.", "Anything else?", "Is that all?"],
    "herbalist": ["Anything else?", "Is that all?"],
    "smith": ["Anything else?", "Is that all?"],
}
const DOES := ["trade", "bed", "back", "bye"]
const BED := 4 # what a night costs
const FREE := 3 # nights that cost nothing
const WAKES := 6.8 # and when it is over

## The recording of a line.
static func voice(kind: String, words: String) -> String:
    return "res://talk/voice/%s_%s.ogg" % [kind, words.md5_text().left(10)]
