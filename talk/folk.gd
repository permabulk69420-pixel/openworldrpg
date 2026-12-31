extends RefCounted
## Who can be talked to, and what they have to say. Everything they say is spoken: after changing a line run
## tools/speech.py. Each thing the player can say is a list: his words, then what happens, and sometimes more:
##     ["Words", "The answer"]                     they answer
##     ["Words", "The answer", [...]]              and there are other things to say about it; "back" leads out again
##     ["Words", "The answer", "bye"]              and that is the end of it
##     ["Words", "The answer", "yes"], or "no"     he does what he was asked to, or does not, and it goes back to the first list
##     ["Words", "trade"], "bed", "nap", "back" or "bye"  something is done, and nothing said
## `first` is what they say the first time, `hello` any other time.
## Somebody who wants a thing done has `asks`, a line like the others that is there until it is done, `needs`, what has to be
## brought, `brought` and `made`, what they say to that, and `after`, what they sell only then. Where nothing is brought but
## something has to be done, `proof` is its name in talk.gd, and `later` what he greets you with afterwards. Where the asking ends in "yes"
## or "no" there is also `again`, what stands in its place after a no, and `asked`, after a yes. Who `pays` takes what was
## brought, and `lends` is what he gives along. If you have a bow already he says `own` and `brought_own` in place of the others.

const FOLK := {
    # Upstairs, on the first morning.
    "waking": {
        "name": "Dorota",
        "speaks": "innkeeper",
        "first": "You're awake. I'm Dorota, this is my inn. Somebody attacked you last night, and Bohdan found you by the side of the road. You're welcome to stay here for a few nights, until you're feeling better. There's a chest by the window you can use while you're here.",
        "hello": ["Anything else?"],
        "says": [["Where am I?", "This is Brodek. Just a little farming town. Not much happens here, usually."],
            ["What's around here?", "Marta has the potion shop, Bohdan's the blacksmith, and Tomas is the butcher. And there's me, if you want a meal or a bed."],
            ["Who's Bohdan?", "Our blacksmith. He's at the smithy, out the front door and left."],
            ["I'll get up.", "bye"]],
        "clips": ["idle", "idle"],
    },
    "herbalist": {
        "name": "Marta",
        "first": "You're the one they found on the road. I'm Marta, the alchemist. I make medicines, oils and poisons. How's your head?",
        "hello": ["What do you need?"],
        "asks": ["It hurts.", "I can help with that, but I'm out of poppies and chamomile. Bring me some and you can brew a draught here.", [
            ["What do they look like?", "Poppies are bright red, on long thin stems. Chamomile is small and white, with a yellow middle."],
            ["Where do they grow?", "Chamomile grows all over town. For poppies, take the south road down to the lake."],
            ["How much do you need?", "Two handfuls of poppies and one of chamomile."],
            ["I'll go and look.", "bye"]]],
        "needs": {&"poppies": 2, &"chamomile": 1},
        "brought": "That's enough. The recipe's in the book on the bench.",
        "made": "That's good work. Take it when the pain gets bad. You can use my bench when you need it.",
        "says": [["Have you been here long?", "All my life. My mother taught me. There's no doctor in Brodek, so people come to me."],
            ["Show me what you have.", "trade"], ["Goodbye.", "bye"]],
        "sells": {&"salve": 3, &"flask": 5, &"herbs": 4},
        "after": {&"draught": 2, &"chamomile": 3},
        "buys": [&"poppies", &"chamomile", &"nettles", &"herbs", &"flask", &"salve", &"draught"],
        "clips": ["listen", "talk"],
    },
    "innkeeper": {
        "name": "Dorota",
        "hello": ["What can I get you?", "Sit down. I'll be with you in a moment."],
        "says": [["What is there to eat and drink?", "trade"], ["I need a bed for the night. (4)", "bed"],
            ["Can I sleep until evening? (4)", "nap"],
            ["Any news?", "Not much. Marta's buying herbs, if you find any. And keep off the south road at night."], ["Goodbye.", "bye"]],
        "sells": {&"torch": 4, &"ale": 9, &"loaf": 4, &"cheese": 2, &"apples": 6},
        "buys": [&"apples", &"loaf", &"cheese", &"mug", &"venison"],
        "clips": ["lean", "lean"],
    },
    "smith": {
        "name": "Bohdan",
        "first": "You're on your feet. Good. I'm Bohdan, I'm the smith here. I found you last night.",
        "hello": ["You need something?"],
        "asks": ["What happened to me?", "You were in the ditch up past the glade, with blood all over your head. I thought you were dead. I got you on the cart and took you to Dorota's.", [
            ["Thank you.", "I had to take two boxes of iron off to make room for you. They're still up there. If you can walk, I'd like them back.", [
                ["I'll get them.", "Take this. It's an old sword, but it's better than nothing. If you've never used one, practise at the ring first.", "yes"],
                ["Not now.", "All right. Come back if you change your mind.", "no"]]]]],
        "again": ["I'll get your boxes.", "Take this. It's an old sword, but it's better than nothing. If you've never used one, practise at the ring first.", "yes"],
        "asked": ["Where are the boxes?", "Take the path north, past the glade. They're on the right, just off the path."],
        "needs": {&"iron": 4},
        "lends": [&"old"],
        "pays": 10,
        "brought": "That's all of it. Good. Keep the sword, and here's something for your trouble.",
        "says": [["Did you see who did it?", "No. You were alone when I got there. If your head's still bad, go and see Marta."],
            ["Show me what you have.", "trade"], ["Goodbye.", "bye"]],
        "sells": {&"arming": 1, &"knife": 2, &"helmet": 1, &"jerkin": 1, &"gloves": 1, &"whetstone": 3, &"horseshoe": 4},
        "buys": [&"helmet", &"jerkin", &"gloves", &"arming", &"old", &"messer", &"knife", &"whetstone", &"horseshoe"],
        "clips": ["idle", "idle"],
    },
    "butcher": {
        "name": "Tomas",
        "first": "I haven't seen you before. I'm Tomas, the butcher. It's mostly pork and mutton here, and I make the sausages myself.",
        "hello": ["What can I get you?"],
        "asks": ["You look worried.", "Something's taking my hens. That's three this week, always at night. I think it's a wolf.", [
            ["I'll wait up for it.", "Take my bow and a knife, then. Stay low, and don't light a torch. He won't come near a fire.", "yes"],
            ["Not now.", "All right.", "no"]]],
        "again": ["I'll wait up for your wolf.", "Take my bow and a knife, then. Stay low, and don't light a torch. He won't come near a fire.", "yes"],
        "own": "Good, you've got a bow. Take a knife for the skin. Stay low, and don't light a torch. He won't come near a fire.",
        "asked": ["Where's the hen house?", "Across the road, by the birch tree. There's a bench you can wait on."],
        "needs": {&"pelt": 1},
        "lends": [&"bow", &"knife"],
        "pays": 25,
        "brought": "That's him, then. Here's your money. Keep the bow, you've earned it.",
        "brought_own": "That's him, then. Here's your money. You've earned it.",
        "says": [["I was attacked up past the glade.", "That was you? Dorota told me about it. I didn't see anything. I'm sorry."],
            ["Where do you get the animals?", "From the farms around here. They bring them in, and I do the slaughtering."],
            ["Do you buy game?", "Yes. Bring me the meat and the hide, and I'll pay you for both. You'll need a knife for it. Bohdan sells them."],
            ["Show me what you have.", "trade"], ["Goodbye.", "bye"]],
        "sells": {&"sausage": 8, &"bacon": 4},
        "buys": [&"venison", &"hide", &"pelt", &"sausage", &"bacon"],
        "clips": ["idle", "idle"],
    },
    # At his table in the inn, and before its door once his mare is back.
    "carter": {
        "name": "Havel",
        "first": "Sit down if you like. I'm not much company today.",
        "hello": ["What is it?", "Yes?"],
        "later": ["She's eating again. We'll be off when she's rested.", "You need something?"],
        "asks": ["Is something wrong?", "Somebody took my mare last night, from right outside. She pulls my cart. I'm stuck here without her.", [
            ["Do you know who?", "There's a camp across the lake. Three men, and one of them has a bow. I can't take on three men.", [
                ["I'll get her back.", "Then go after dark. You don't have to fight them. Just get her loose and ride.", "yes"],
                ["Not now.", "All right.", "no"]]]]],
        "again": ["I'll get your mare back.", "Then go after dark. You don't have to fight them. Just get her loose and ride.", "yes"],
        "asked": ["Where's the camp?", "Take the south road down to the lake, and follow the shore round to the far side. You'll see their fire."],
        "proof": "mare",
        "pays": 60,
        "brought": "That's her. I didn't think I'd see her again. Here, you've earned it.",
        "says": [["What do you carry?", "Salt and cloth, mostly. Iron for Bohdan. I go between here and the town on the hill."], ["Goodbye.", "bye"]],
        "clips": ["drink", "talk"],
    },
    # The rough tavern in the walled town.
    "landlord": {
        "name": "Vilem",
        "first": "I don't know you. I'm Vilem, this is my place. It's quiet now. Sit where you like.",
        "hello": ["What'll it be?", "Take a seat."],
        "says": [["What is there to eat and drink?", "trade"],
            ["Is it always this quiet?", "In the day, yes. They come in when the work's done. Drovers and tanners, mostly."],
            ["What's under the hatch?", "The cellar. They fight down there. You can go and look, if you want."],
            ["Do you have a bed?", "No, the rooms upstairs are let. Try the inn on the square."], ["Goodbye.", "bye"]],
        "sells": {&"ale": 12, &"loaf": 4, &"cheese": 3, &"sausage": 4},
        "buys": [&"venison", &"sausage", &"bacon", &"loaf", &"cheese", &"apples", &"mug"],
        "clips": ["lean", "lean"],
    },
    # The market in the walled town.
    "breadwife": {
        "name": "Jana",
        "first": "The bread's from this morning. I'm Jana. Tell me what you want.",
        "hello": ["What can I get you?"],
        "says": [["Show me what you have.", "trade"], ["Goodbye.", "bye"]],
        "sells": {&"loaf": 8, &"roll": 10, &"apples": 12},
        "buys": [&"apples", &"pear"],
        "clips": ["idle", "idle"],
    },
    "grower": {
        "name": "Matej",
        "first": "Cheese, apples and onions. They're from my own farm, below the hill.",
        "hello": ["Do you need anything?"],
        "says": [["Show me what you have.", "trade"], ["Goodbye.", "bye"]],
        "sells": {&"cheese": 6, &"apples": 10, &"pear": 8, &"onion": 12},
        "buys": [&"cheese", &"onion"],
        "clips": ["idle", "idle"],
    },
    "clothier": {
        "name": "Kamil",
        "first": "Wool and linen, by the length. The tailor makes the clothes.",
        "hello": ["Good wool, all of it."],
        "says": [["I'm only looking.", "Go ahead."], ["Goodbye.", "bye"]],
        "clips": ["idle", "idle"],
    },
}
# What people say to somebody who passes them, without stopping to talk. The first is said the first time.
const PASSING := {
    "watch_a": ["Go on in. Leave your weapons alone while you're inside.", "Go on."],
    "watch_b": ["The market's straight ahead, on the square.", "Straight ahead."],
    "watch_c": ["You're new here.", "Move along."],
    "watch_d": ["Don't block the street.", "Move along."],
    "loader": ["I'm waiting for the rest of the load."],
    "goodwife": ["Excuse me."],
    "matron": ["Good day."],
    "tenant": ["I can't stop, sorry.", "Good day."],
    "elder": ["Good day to you."],
}
# What somebody says whom you have hit: at once, when a guard is there already, and as long as it has not been settled.
const HIT := ["What's wrong with you? Guard!", "Guard! Over here!", "Stay away from me."]
# And what the guards say, all of them.
const GUARD := {
    "stop": ["That's enough. You don't hit people in this town. Pay the fine, or you spend the night in a cell.", "Stop, criminal scum! Pay the fine, or you spend the night in a cell."],
    "paid": "Keep your hands to yourself.",
    "taken": "Then you're coming with me.",
    "refused": "Then pay with your blood!",
    "walks": "Stop, or I'll drag you there.",
}
# Said by the game itself, whatever has been asked.
const MORE := {
    "innkeeper": ["You don't have enough for a bed. Come back when you do.", "Anything else?", "Is that all?"],
    "herbalist": ["Anything else?", "Is that all?"],
    "smith": ["Anything else?", "Is that all?"],
    "butcher": ["Anything else?", "Is that all?"],
    "landlord": ["Anything else?", "Is that all?"],
    # The men in the camp across the lake: when they see somebody, when they have had enough, and when he goes.
    "bandit_a": ["That's close enough. Turn around.", "You were told.", "Go on, walk away.", "The horse! Get up!"],
    "bandit_b": ["Who's that?", "Get him!", "Don't come back.", "He's got the horse!"],
    "bandit_c": ["Somebody's coming.", "Take his purse.", "He's leaving.", "Wake up! He's taking the horse!"],
    # And the one at the boxes past the glade.
    "bandit_d": ["These are mine. Keep walking.", "Have it your way.", "That's it. Keep going."],
}
# What guests of a room say to each other, in turn.
const CHAT := {
    "hill_tavern": [["drover", "You're not working today?"], ["tanner", "The river's too low. I can't rinse anything until it rains."],
        ["drover", "It'll rain by Sunday."], ["tanner", "It had better."],
        ["drover", "What are you asking for a cow hide now?"], ["tanner", "Same as before. I haven't put it up."],
        ["drover", "I'm taking the sheep down to Brodek on Monday. Do you need anything from there?"], ["tanner", "Salt. I always need salt."]],
}
const DOES := ["trade", "bed", "nap", "back", "bye"]
const BED := 4 # what a night costs
const FREE := 3 # nights that cost nothing
const WAKES := 6.8 # and when it is over
const DUSK := 20.6 # or, for somebody who lies down by day

## The recording of a line.
static func voice(kind: String, words: String) -> String:
    return "res://talk/voice/%s_%s.ogg" % [kind, words.md5_text().left(10)]
