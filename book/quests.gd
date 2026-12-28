extends RefCounted
## What there is to do: a list on the left, those that are done at its end, and on the right all about the one that is picked.
## Below the list a dial shows what hour it is.
## Whoever has something to be done adds a function that says how it stands, or nothing as long as nobody has asked for it:
##     {"name": ..., "who": ..., "about": ..., "steps": [["What to do", is it done], ...], "done": is all of it}

const Pen := preload("pen.gd")
const Dial := preload("dial.gd")
const ROW := 150.
const TOP := 400.
const DIAL := Vector3(620., 1280., 340.) # its middle, and how wide it is

var book: Node3D
var day: Node3D # day.gd
var all: Array[Callable] = []
var list: Array[Dictionary] = []
var picked := ""
var over: Variant = null
var spin := Basis.IDENTITY # nothing hangs over these pages

func _init(for_: Node3D) -> void:
    book = for_

func add(tells: Callable) -> void:
    all.append(tells)

func open(left: SubViewport, right: SubViewport) -> void:
    list.clear()
    for tells in all:
        var q: Dictionary = tells.call()
        if q:
            list.append(q)
    # The last to come is the first on the page.
    list.reverse()
    list = list.filter(func(q: Dictionary) -> bool: return not q.done) + list.filter(func(q: Dictionary) -> bool: return q.done)
    if list and not list.any(func(q: Dictionary) -> bool: return q.name == picked):
        picked = list[0].name
    left.set_page(load("res://book/quests.webp"), null, _names)
    right.set_page(load("res://book/quests_right.webp"), null, _about)
    book.redraw()

func _names(c: Control) -> void:
    if day:
        Pen.write(c, Vector2(DIAL.x, DIAL.y - DIAL.z / 2. - 34.), "%s, day %d" % [Dial.called(day.hour), day.days + 1], "ital", 50, Pen.INK, .5)
        Dial.paint(c, Vector2(DIAL.x, DIAL.y), DIAL.z, day.hour)
    if not list:
        Pen.write(c, Vector2(600., 560.), "Nobody has asked you for anything yet.", "ital", 50, Pen.INK, .5)
    for i in list.size():
        var q := list[i]
        var r := _row(i)
        var faint := .55 if q.done else 1.
        if q.name == picked:
            c.draw_rect(r, Pen.INK, false, 9.)
            c.draw_rect(r, Pen.GOLD, false, 5.6)
        elif over is int and over == i:
            c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
        Pen.write(c, r.position + Vector2(30., 62.), q.name, "bold", 58, Color(Pen.RED if q.name == picked else Pen.INK, faint))
        Pen.write(c, r.position + Vector2(30., 112.), "Done" if q.done else q.who, "ital", 42, Color(Pen.INK, faint))

func _about(c: Control) -> void:
    for q in list:
        if q.name != picked:
            continue
        var y := Pen.tell(c, Vector2(130., 260.), q.name, "bold", 70, 860., 78., Pen.INK, 0.)
        Pen.write(c, Vector2(130., y - 14.), q.who, "ital", 46)
        y = Pen.tell(c, Vector2(130., y + 86.), q.about, "text", 48, 860., 62., Pen.INK, 0.) + 40.
        for s: Array in q.steps:
            _mark(c, Vector2(152., y - 16.), s[1])
            y = Pen.tell(c, Vector2(200., y), s[0], "text" if s[1] else "bold", 48, 790., 62., Color(Pen.INK, .55 if s[1] else 1.), 0.) + 22.

## A small diamond, filled in when it is done.
func _mark(c: Control, at: Vector2, done: bool) -> void:
    var r := 15.
    var shape := PackedVector2Array([at + Vector2(0, -r), at + Vector2(r, 0), at + Vector2(0, r), at + Vector2(-r, 0)])
    if done:
        c.draw_colored_polygon(shape, Pen.GOLD)
    shape.append(shape[0])
    c.draw_polyline(shape, Pen.INK, 3., true)

func _row(i: int) -> Rect2:
    return Rect2(205., TOP + ROW * i, 860., ROW - 16.)

func spot(side: int, at: Vector2) -> Variant:
    if side == 0:
        for i in list.size():
            if _row(i).has_point(at):
                return i
    return null

func hover(side: int, what: Variant) -> void:
    var now: Variant = what if side == 0 else null
    if now != over:
        over = now
        book.redraw()

func press(side: int, what: Variant) -> void:
    if side == 0 and what is int and what < list.size():
        picked = list[what].name
        book.redraw()

func turned() -> void:
    pass

func offered(_side: int, _what: Variant) -> StringName:
    return &""

func refresh() -> void:
    pass

func close() -> void:
    pass
