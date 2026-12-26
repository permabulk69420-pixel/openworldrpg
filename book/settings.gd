extends RefCounted
## The page on which one says how the game is to run. For now that is only SpaceWarp.

const Pen := preload("pen.gd")
const CHOICES := {"On": Rect2(640., 392., 150., 92.), "Off": Rect2(820., 392., 170., 92.)}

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
    Pen.write(c, Vector2(214., 456.), "SpaceWarp", "bold", 66)
    for word: String in CHOICES:
        var r: Rect2 = CHOICES[word]
        var picked: bool = (word == "On") == book.player.warp
        if picked:
            c.draw_rect(r, Pen.INK, false, 9.)
            c.draw_rect(r, Pen.GOLD, false, 5.6)
        elif over == word:
            c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
        Pen.write(c, Vector2(r.get_center().x, 458.), word, "bold" if picked else "text", 60, Pen.RED if picked or over == word else Pen.INK, .5)
    Pen.tell(c, Vector2(600., 584.), "On, the game draws 45 pictures a second and the headset makes the ones between. It runs far more easily, but what moves fast can smear. Off, every picture is drawn, up to 72 a second.", "text", 48, 780., 62.)

func spot(side: int, at: Vector2) -> Variant:
    if side == 0:
        for word: String in CHOICES:
            if (CHOICES[word] as Rect2).grow(14.).has_point(at):
                return word
    return null

func hover(side: int, what: Variant) -> void:
    var now: Variant = what if side == 0 else null
    if now != over:
        over = now
        book.redraw()

func press(_side: int, what: Variant) -> void:
    if what is String and CHOICES.has(what):
        book.player.set_warp(what == "On")
        book.redraw()
