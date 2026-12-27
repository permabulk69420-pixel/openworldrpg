extends RefCounted
## Writing and drawing on the pages.

const INK := Color(.105, .058, .030, .95)
const RED := Color(.585, .095, .050, .95)
const GOLD := Color(.74, .49, .13)
const SKIN := Color(.86, .75, .53) # the vellum
const FACES := {"text": "Almendra-Regular", "bold": "Almendra-Bold", "ital": "Almendra-Italic", "title": "UnifrakturCook-Bold"}

# What has been drawn with has to be kept, or it is gone before the page is painted.
static var kept := {}

static func keep(path: String) -> Resource:
    if not kept.has(path):
        kept[path] = load(path)
    return kept[path]

static func face(kind: String) -> Font:
    return keep("res://book/fonts/%s.ttf" % FACES[kind])

static func wide(words: String, kind: String, size: int) -> float:
    return face(kind).get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x

## `at` is on the line the letters stand on. `run` is 0 to start there, .5 for the middle and 1 to end there. With `halo` the
## drawing behind gives way a little.
static func write(c: CanvasItem, at: Vector2, words: String, kind: String, size: int, colour := INK, run := 0., halo := 0) -> void:
    at.x -= wide(words, kind, size) * run
    if halo:
        c.draw_string_outline(face(kind), at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, halo, Color(SKIN, .55))
        c.draw_string_outline(face(kind), at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, halo / 2, Color(SKIN, .55))
    c.draw_string(face(kind), at, words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, colour)

## Broken into lines no longer than `most`, each under the one before, all about the same middle, or from the left with a `run`
## of 0. Says where the next line would stand.
static func tell(c: CanvasItem, at: Vector2, words: String, kind: String, size: int, most: float, apart: float, colour := INK, run := .5) -> float:
    var line := ""
    for word in words.split(" "):
        if line and wide(line + " " + word, kind, size) > most:
            write(c, at, line, kind, size, colour, run)
            at.y += apart
            line = word
        else:
            line = word if line.is_empty() else line + " " + word
    write(c, at, line, kind, size, colour, run)
    return at.y + apart

static func drawing(c: CanvasItem, what: String, at: Vector2, size: float) -> void:
    c.draw_texture_rect(keep("res://book/drawn/%s.webp" % what), Rect2(at - Vector2.ONE * size / 2., Vector2.ONE * size), false)
