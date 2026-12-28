extends SceneTree
## Lists every line that is spoken, for tools/speech.py.
const Folk := preload("res://talk/folk.gd")
var out := {}

func _initialize() -> void:
    for kind: String in Folk.FOLK:
        var f: Dictionary = Folk.FOLK[kind]
        var who: String = f.get("speaks", kind)
        for words: String in f.hello + ([f.first] if f.has("first") else []):
            add(who, words)
        walk(who, f.says)
        for part: String in ["asks", "again", "asked"]:
            if f.has(part):
                walk(who, [f[part]])
        for part: String in ["brought", "made", "own", "brought_own"]:
            if f.has(part):
                add(who, f[part])
    for who: String in Folk.MORE:
        for words: String in Folk.MORE[who]:
            add(who, words)
    for who: String in Folk.PASSING:
        for words: String in Folk.PASSING[who]:
            add(who, words)
    for room: String in Folk.CHAT:
        for line: Array in Folk.CHAT[room]:
            add(line[0], line[1])
    FileAccess.open("res://tools/cache/lines.json", FileAccess.WRITE).store_string(JSON.stringify(out, " "))
    quit()

func walk(who: String, says: Array) -> void:
    for line: Array in says:
        if not line[1] in Folk.DOES:
            add(who, line[1])
        if line.size() > 2 and line[2] is Array:
            walk(who, line[2])

func add(who: String, words: String) -> void:
    out[Folk.voice(who, words)] = [who, words]
