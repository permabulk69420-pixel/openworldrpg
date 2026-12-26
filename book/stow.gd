extends "trade.gd"
## A chest, opened as the pages of trade are, but nothing here has a price. What is in it lies on the left page, and on the
## right everything of yours. `stock` is what the chest holds.

const BY := 9 # to a page
const ONE := Rect2(-250., 1398., 290., 92.) # the word for a single one, when there are more,
const ALL := Rect2(60., 1398., 190., 92.) # and for the lot
const WORDS := ["Take out", "Put in"]
const ALONE := [&"sword", &"shield", &"bow", &"arrows"] # there is one of each, and what looks after it says where it is

var sheet := [0, 0]

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/chest.webp"), null, _write.bind(0))
    right.set_page(load("res://book/yours.webp"), null, _write.bind(1))
    was = ""
    kind = [&"", &""]
    sheet = [0, 0]
    refresh()

func many(side: int, k: StringName) -> int:
    # The arrows go wherever the bow does.
    if side == 0:
        return stock.get(&"bow" if k == &"arrows" else k, 0)
    return book.tabs[0].many(k)

func all(side: int) -> Array:
    return List.KINDS.keys().filter(func(k: StringName): return many(side, k) > 0)

func have(side: int) -> Array:
    return all(side).slice(sheet[side] * BY, sheet[side] * BY + BY)

func sheets(side: int) -> int:
    return maxi(1, ceili(all(side).size() / float(BY)))

func refresh() -> void:
    var now := str([0, 1].map(func(side: int): return all(side).map(func(k: StringName): return [k, many(side, k)])))
    if now == was:
        return
    was = now
    for side in 2:
        sheet[side] = mini(sheet[side], sheets(side) - 1)
        if kind[side] != &"" and not kind[side] in have(side):
            kind[side] = &""
    book.redraw()

# ------------------------------------------------------------------ what is written

func _arrow(side: int, way: int) -> Rect2:
    return Rect2(FOOT[side] + 340. * way - 40., 1404., 80., 80.)

## What there is to press for the thing that is picked: where, the word, and what it does.
func _presses(side: int) -> Array:
    var at := Vector2(FOOT[side], 0.)
    var n := many(side, kind[side])
    if n > 1:
        return [[Rect2(ONE.position + at, ONE.size), WORDS[side], "one"], [Rect2(ALL.position + at, ALL.size), "All %d" % n, "all"]]
    return [[Rect2(PRESS.position + at, PRESS.size), WORDS[side], "one"]]

func _write(c: Control, side: int) -> void:
    var list := have(side)
    if sheets(side) > 1:
        Pen.write(c, Vector2([1140., 944.][side], 290.), "%d of %d" % [sheet[side] + 1, sheets(side)], "ital", 48, Pen.INK, 1.)
        for way: int in [-1, 1]:
            var m := _arrow(side, way).get_center()
            var on: bool = sheet[side] + way >= 0 and sheet[side] + way < sheets(side)
            var lit: bool = over[side] is Vector2i and over[side].x == way
            c.draw_colored_polygon(PackedVector2Array([m + Vector2(20. * way, 0), m + Vector2(-14. * way, -20.), m + Vector2(-14. * way, 20.)]), Color(Pen.RED if lit else Pen.INK, 1. if on else .25))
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
        Pen.drawing(c, k, r.get_center() + Vector2(0, -31.), 230.)
        var words := List.named(k, many(side, k))
        var bold := "bold" if k == kind[side] else "text"
        Pen.write(c, Vector2(r.get_center().x, r.position.y + 290.), words, bold, mini(43, int(43. * 284. / Pen.wide(words, bold, 43))), Pen.RED if k == kind[side] else Pen.INK, .5)
    if list.is_empty():
        Pen.tell(c, Vector2(FOOT[side], 760.), ["The chest is empty.", "You have nothing with you."][side], "ital", 52, 540., 64.)
        return
    if kind[side] == &"":
        Pen.write(c, Vector2(FOOT[side], 1460.), ["Pick what to take out", "Pick what to put in"][side], "ital", 48, Pen.INK, .5)
        return
    for p: Array in _presses(side):
        var r: Rect2 = p[0]
        var lit: bool = over[side] is String and over[side] == p[2]
        c.draw_rect(r, Color(Pen.RED, .16 if lit else .07))
        c.draw_rect(r, Pen.INK, false, 5.)
        c.draw_rect(r.grow(-7.), Color(Pen.RED, .8), false, 2.2)
        Pen.write(c, Vector2(r.get_center().x, 1462.), p[1], "bold", 54, Pen.RED if lit else Pen.INK, .5)

# ------------------------------------------------------------------ what can be pointed at

func spot(side: int, at: Vector2) -> Variant:
    if kind[side] != &"":
        for p: Array in _presses(side):
            if (p[0] as Rect2).grow(9.).has_point(at):
                return p[2]
    if sheets(side) > 1:
        for way: int in [-1, 1]:
            if _arrow(side, way).grow(12.).has_point(at) and sheet[side] + way >= 0 and sheet[side] + way < sheets(side):
                return Vector2i(way, 0)
    var list := have(side)
    for i in list.size():
        if _cell(side, i).has_point(at):
            return list[i]
    return null

func press(side: int, what: Variant) -> void:
    if what == null:
        return
    if what is StringName:
        kind[side] = what
    elif what is Vector2i:
        sheet[side] += what.x
        kind[side] = &""
    elif kind[side] != &"":
        var k := kind[side]
        for i in many(side, k) if what == "all" else 1:
            _move(side, k)
        book.stowed()
        refresh()
    book.redraw()

## One of them, out of the chest or into it.
func _move(side: int, k: StringName) -> void:
    var bag: Dictionary = book.things.bag
    if k == &"arrows":
        k = &"bow"
    if side == 0:
        stock[k] -= 1
        if k in ALONE:
            _keeps(k).give_back()
        else:
            bag[k] = bag.get(k, 0) + 1
        return
    if k in ALONE:
        _keeps(k).put_away()
    elif bag.get(k, 0) > 0:
        bag[k] -= 1
    else: # the one at his side
        book.combat.lay_down(k)
    stock[k] = stock.get(k, 0) + 1

func _keeps(k: StringName) -> Node3D:
    return {&"sword": book.combat, &"shield": book.shield, &"bow": book.archery}[k]
