extends RefCounted
## Who can be talked to, and what they have to say. Everything they say is spoken: after changing a line run
## tools/speech.py. Each thing the player can say is a list: his words, then what happens, and sometimes more:
##     ["Words", "The answer"]                     they answer
##     ["Words", "The answer", [...]]              and there are other things to say about it; "back" leads out again
##     ["Words", "The answer", "bye"]              and that is the end of it
##     ["Words", "trade"], "bed", "back" or "bye"  something is done, and nothing said
## `first` is what they say the first time, `hello` any other time.

# What Dorota knows about the night before.
const NIGHT := [
    ["What happened to me?", "Somebody beat you and left you at the side of the road. That's all I know. I was hoping you could tell me the rest.", [
        ["I don't remember any of it.", "Then don't push at it. A knock like that, it comes back when it wants to. Or it doesn't."],
        ["Did they rob me?", "That's the odd part. Your purse still has coins in it. I looked, I won't lie to you. Whoever they were, they weren't after money."],
        ["I wanted to ask something else.", "back"]]],
    ["Who found me?", "Bohdan did, our blacksmith. He nearly ran you over with his cart in the dark, and then he carried you up those stairs himself.", [
        ["Where do I find him?", "At the smithy, all day long. Go out the front door, turn left, and follow the hammering. You can't miss it."],
        ["Did he see who did it?", "He didn't say much. He never does. You'd best ask him yourself."],
        ["I wanted to ask something else.", "back"]]],
    ["What do I owe you for the bed?", "Nothing. Stay a couple of nights, until you feel better. After that it's four coins, the same as anyone."],
]

const FOLK := {
    # Upstairs, on the first morning.
    "waking": {
        "name": "Dorota",
        "speaks": "innkeeper",
        "first": "There you are. You've been asleep since last night, and I'd half given up on you. You're at the inn. I'm Dorota.",
        "hello": ["Still dizzy? Sit a while, nobody's chasing you."],
        "says": NIGHT + [["I think I'll get up.", "Slowly, then. Those stairs are steep. I'll see to the bed, and come down after you.", "bye"]],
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
            ["About the night I was found.", "What about it?", NIGHT + [["I wanted to ask something else.", "back"]]],
            ["Any news?", "Marta at the herb shop is paying for flowers. For flowers! And the smith's in a mood again."], ["Goodbye.", "bye"]],
        "sells": {&"torch": 4, &"ale": 9, &"loaf": 4, &"cheese": 2, &"apples": 6},
        "buys": [&"apples", &"loaf", &"cheese", &"herbs", &"chamomile"],
        "clips": ["lean", "lean"],
    },
    "smith": {
        "name": "Bohdan",
        "first": "Ha. You're walking. I had you for dead when I lifted you onto the cart.",
        "hello": ["Talk loud. I've been at this since the cock crew.", "If it's a horse, it waits its turn."],
        "says": [["Show me what you have.", "trade"],
            ["Dorota says you found me.", "At the side of the road, just after dark. I was bringing iron home. The horse stopped and wouldn't go on, and there you were in the ditch, all blood and mud.", [
                ["Did you see who did it?", "Three men on horses. They came past me in a hurry, right before I found you. I never saw a face."],
                ["Did they say anything?", "One of them shouted that they'd be in the next town by morning. That's all I heard. If I were you, I'd let them go."],
                ["Which way did they go?", "Straight on down the road, away from here. It goes all the way to the next town."],
                ["Thank you for helping me.", "I needed the horse to move. You were in the way."],
                ["I wanted to ask something else.", "back"]]],
            ["What are you making?", "Nails. It's always nails. Nobody ever wants a sword on a Tuesday."], ["Goodbye.", "bye"]],
        "sells": {&"knife": 2, &"whetstone": 3, &"horseshoe": 4},
        "buys": [&"knife", &"whetstone", &"horseshoe"],
        "clips": ["idle", "idle"],
    },
}
# Said by the game itself, whatever has been asked.
const MORE := {
    "innkeeper": ["Easy now. Don't sit up too fast.", "You're short, and I don't do beds on trust.", "Anything else?", "Is that all?"],
    "herbalist": ["Anything else?", "Is that all?"],
    "smith": ["Anything else?", "Is that all?"],
}
const DOES := ["trade", "bed", "back", "bye"]
const BED := 4 # what a night costs
const FREE := 2 # after this many days
const WAKES := 6.8 # and when it is over

## The recording of a line.
static func voice(kind: String, words: String) -> String:
    return "res://talk/voice/%s_%s.ogg" % [kind, words.md5_text().left(10)]
