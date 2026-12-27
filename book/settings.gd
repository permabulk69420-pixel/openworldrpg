extends RefCounted
## The page on which one says how the game is to run.

const Pen := preload("pen.gd")
# What it is called, what it does, and where on the page.
const ROWS := [
    ["SpaceWarp", "On, the game draws 45 pictures a second and the headset makes the ones between. It runs far more easily, but what moves fast can smear. Off, every picture is drawn, up to 72 a second.", 456.],
    ["Seated", "For playing in a chair. It lifts you to standing height. Sit the way you mean to play, then turn it on.", 1010.],
]
const WORDS := {"On": Rect2(640., -64., 150., 92.), "Off": Rect2(820., -64., 170., 92.)}

var book: Node3D
var over: Variant = null
var spin := Basis.IDENTITY # nothing hangs over these pages

func _init(for_: Node3D) -> void:
    book = for_

func turned() -> void:
    pass

func offered(_side: int, _what: Variant) -> StringName:
    return &""

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/settings.webp"), null, _write)
    right.set_page(load("res://book/settings_right.webp"), null, Callable())
    book.redraw()

func close() -> void:
    pass

func refresh() -> void:
    pass

func _write(c: Control) -> void:
    for i in ROWS.size():
        var y: float = ROWS[i][2]
        Pen.write(c, Vector2(214., y), ROWS[i][0], "bold", 66)
        for word: String in WORDS:
            var r := _where(i, word)
            var picked := (word == "On") == _is(i)
            var under: bool = over is Array and over[0] == i and over[1] == word
            if picked:
                c.draw_rect(r, Pen.INK, false, 9.)
                c.draw_rect(r, Pen.GOLD, false, 5.6)
            elif under:
                c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
            Pen.write(c, Vector2(r.get_center().x, y + 2.), word, "bold" if picked else "text", 60, Pen.RED if picked or under else Pen.INK, .5)
        Pen.tell(c, Vector2(600., y + 128.), ROWS[i][1], "text", 48, 780., 62.)

func _where(row: int, word: String) -> Rect2:
    var r: Rect2 = WORDS[word]
    return Rect2(r.position + Vector2(0, ROWS[row][2]), r.size)

func _is(row: int) -> bool:
    return book.player.warp if row == 0 else book.player.seated

func spot(side: int, at: Vector2) -> Variant:
    if side == 0:
        for i in ROWS.size():
            for word: String in WORDS:
                if _where(i, word).grow(14.).has_point(at):
                    return [i, word]
    return null

func hover(side: int, what: Variant) -> void:
    var now: Variant = what if side == 0 else null
    if now != over:
        over = now
        book.redraw()

func press(_side: int, what: Variant) -> void:
    if what is Array:
        if what[0] == 0:
            book.player.set_warp(what[1] == "On")
        else:
            book.player.set_seated(what[1] == "On")
        book.redraw()
