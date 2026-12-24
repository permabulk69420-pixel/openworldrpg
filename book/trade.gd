extends RefCounted
## Buying and selling. What the other one has lies on the left page, and on the right whatever of yours is wanted. Pick a
## thing on either page; what it costs and the word to press are at the foot of that page.

const Pen := preload("pen.gd")
const List := preload("res://things/list.gd")
const CELL := Vector2(313.3, 330.)
const INNER := Vector2(300., 318.)
const FIRST := [Vector2(206.7, 344.), Vector2(64., 344.)]
const FOOT := [676., 534.] # the middle of what is written on each page
const PRESS := Rect2(-250., 1398., 500., 92.)

var book: Node3D
var who: Dictionary # one of talk/folk.gd
var stock: Dictionary # what is left of what they sell
var kind: Array[StringName] = [&"", &""] # picked, on each page
var over := [null, null]
var was := ""
var spin := Basis.IDENTITY # nothing hangs over these pages

func _init(for_: Node3D) -> void:
    book = for_

func turned() -> void:
    pass

func offered(_side: int, _what: Variant) -> StringName:
    return &""

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/wares.webp"), null, _write.bind(0))
    right.set_page(load("res://book/yours.webp"), null, _write.bind(1))
    was = ""
    kind = [&"", &""]
    refresh()

func close() -> void:
    pass

func many(side: int, k: StringName) -> int:
    return stock.get(k, 0) if side == 0 else book.things.bag.get(k, 0)

func have(side: int) -> Array:
    return List.KINDS.keys().filter(func(k: StringName): return many(side, k) > 0 and (side == 0 or k in who.buys)).slice(0, 9)

func cost(side: int, k: StringName) -> int:
    return List.price(k) if side == 0 else List.gets(k)

func refresh() -> void:
    var now := str([stock, book.things.bag, book.coins])
    if now == was:
        return
    was = now
    for side in 2:
        if kind[side] != &"" and not kind[side] in have(side):
            kind[side] = &""
    book.redraw()

# ------------------------------------------------------------------ what is written

func _cell(side: int, i: int) -> Rect2:
    return Rect2(FIRST[side] + CELL * Vector2(i % 3, floori(i / 3.)), INNER)

func _press(side: int) -> Rect2:
    return Rect2(PRESS.position + Vector2(FOOT[side], 0.), PRESS.size)

func _coins(c: Control, at: Vector2, n: int, size: int, colour := Pen.INK) -> void:
    var w := Pen.wide(str(n), "bold", size)
    var whole := w + size * .95
    Pen.drawing(c, "coin", at + Vector2(-whole / 2. + size * .42, -size * .30), size * .95)
    Pen.write(c, at + Vector2(whole / 2., 0.), str(n), "bold", size, colour, 1.)

func _write(c: Control, side: int) -> void:
    var list := have(side)
    # Whose they are, and on the right what is in your purse.
    if side == 0:
        Pen.write(c, Vector2(1140., 290.), who.name, "ital", 56, Pen.RED, 1.)
    else:
        Pen.drawing(c, "coin", Vector2(905., 271.), 62.)
        Pen.write(c, Vector2(944., 289.), str(book.coins), "bold", 54)
    for i in list.size():
        var k: StringName = list[i]
        var r := _cell(side, i)
        if k == over[side]:
            c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
        if k == kind[side]:
            c.draw_rect(r, Pen.INK, false, 9.)
            c.draw_rect(r, Pen.GOLD, false, 5.6)
            for corner: Vector2 in [r.position, r.position + Vector2(r.size.x, 0), r.position + Vector2(0, r.size.y), r.end]:
                c.draw_circle(corner, 11., Pen.INK, true, -1., true)
                c.draw_circle(corner, 9.2, Pen.GOLD, true, -1., true)
        Pen.drawing(c, k, r.get_center() + Vector2(0, -42.), 208.)
        var words := List.named(k, many(side, k))
        var bold := "bold" if k == kind[side] else "text"
        Pen.write(c, Vector2(r.get_center().x, r.position.y + 254.), words, bold, mini(41, int(41. * 284. / Pen.wide(words, bold, 41))), Pen.RED if k == kind[side] else Pen.INK, .5)
        _coins(c, Vector2(r.get_center().x, r.position.y + 301.), cost(side, k), 41)
    if list.is_empty():
        Pen.tell(c, Vector2(FOOT[side], 760.), "All gone. Come back tomorrow." if side == 0 else "You have nothing that %s wants." % who.name, "ital", 52, 540., 64.)
        return
    if kind[side] == &"":
        Pen.write(c, Vector2(FOOT[side], 1460.), "Pick what you want" if side == 0 else "Pick what to sell", "ital", 48, Pen.INK, .5)
        return
    var r := _press(side)
    var short: int = cost(0, kind[0]) - book.coins if side == 0 else 0
    if short > 0:
        Pen.write(c, Vector2(FOOT[side], 1460.), "You are %d short" % short, "ital", 52, Pen.INK, .5)
        return
    var lit: bool = over[side] is String
    c.draw_rect(r, Color(Pen.RED, .16 if lit else .07))
    c.draw_rect(r, Pen.INK, false, 5.)
    c.draw_rect(r.grow(-7.), Color(Pen.RED, .8), false, 2.2)
    var word := "Buy for" if side == 0 else "Sell for"
    var w := Pen.wide(word, "bold", 54)
    var n := str(cost(side, kind[side]))
    var all := w + 84. + Pen.wide(n, "bold", 54)
    var x := FOOT[side] as float - all / 2.
    Pen.write(c, Vector2(x, 1462.), word, "bold", 54, Pen.RED if lit else Pen.INK)
    Pen.drawing(c, "coin", Vector2(x + w + 46., 1445.), 54.)
    Pen.write(c, Vector2(x + all, 1462.), n, "bold", 54, Pen.RED if lit else Pen.INK, 1.)

# ------------------------------------------------------------------ what can be pointed at

func spot(side: int, at: Vector2) -> Variant:
    if kind[side] != &"" and _press(side).grow(12.).has_point(at):
        return "do"
    var list := have(side)
    for i in list.size():
        if _cell(side, i).has_point(at):
            return list[i]
    return null

func hover(side: int, what: Variant) -> void:
    var now := [null, null]
    if side < 2:
        now[side] = what
    if str(now) != str(over):
        over = now
        book.redraw()

func press(side: int, what: Variant) -> void:
    if what == null:
        return
    if what is StringName:
        kind[side] = what
    elif kind[side] != &"":
        _deal(side, kind[side])
    book.redraw()

func _deal(side: int, k: StringName) -> void:
    var n := cost(side, k)
    if side == 0 and book.coins < n:
        return
    var bag: Dictionary = book.things.bag
    if side == 0:
        book.coins -= n
        stock[k] -= 1
        bag[k] = bag.get(k, 0) + 1
    else:
        book.coins += n
        bag[k] -= 1
        stock[k] = stock.get(k, 0) + 1
    book.chink()
    refresh()
