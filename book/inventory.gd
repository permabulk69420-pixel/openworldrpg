extends RefCounted
## What you have. The left page lists it, the right one tells about the one that is picked, which hangs over the page.

const Pen := preload("pen.gd")
const List := preload("res://things/list.gd")
const Things := preload("res://things/things.gd")
const CELL := Vector2(313.3, 353.3)
const FIRST := Vector2(206.7, 372.)
const INNER := Vector2(300., 341.)
const RING := Vector2(580., 533.) # the middle of the ring on the right page, and how big it is
const WIDE := 373.

# How each thing hangs there: how much bigger or smaller than it is, which way it is turned (degrees, and the order is YXZ),
# where its middle is, how far it hangs over the page, and its shadow: from here, by way of here, to there, and how wide.
const HANGS := {
    &"bow": [.405, Vector3(0, -68, -38), Vector3(0, 0, .075), .085, [Vector3(0, -.71, .15), Vector3.ZERO, Vector3(0, .71, .15), .014]],
    &"arrows": [.52, Vector3(90, 0, 0), Vector3(0, 0, -.375), .07, [Vector3(.103, 0, -.744), Vector3.ZERO, Vector3(-.118, .028, -.743), .012]],
    &"sword": [.44, Vector3(0, 14, 42), Vector3(0, .34, 0), .08, [Vector3(0, -.2, 0), Vector3(0, .1, 0), Vector3(0, .88, 0), .030]],
    &"apples": [2.4, Vector3(32, 20, -8), Vector3.ZERO, .13, [Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, .034]],
    &"loaf": [1.45, Vector3(18, 0, -68), Vector3.ZERO, .11, [Vector3(0, -.055, 0), Vector3.ZERO, Vector3(0, .055, 0), .040]],
    &"flask": [1.95, Vector3(16, 0, -12), Vector3(0, .030, 0), .12, [Vector3.ZERO, Vector3(0, .02, 0), Vector3(0, .08, 0), .030]],
    &"herbs": [1.3, Vector3(12, 0, 14), Vector3(0, .045, 0), .10, [Vector3(0, -.06, 0), Vector3(0, .06, 0), Vector3(0, .13, 0), .040]],
    &"torch": [.60, Vector3(0, 0, 38), Vector3(0, .10, 0), .08, [Vector3(0, -.15, 0), Vector3(0, .10, 0), Vector3(0, .35, 0), .020]],
    &"cheese": [2.2, Vector3(22, 28, -58), Vector3(0, -.002, 0), .12, [Vector3(0, -.032, 0), Vector3.ZERO, Vector3(0, .032, 0), .032]],
    &"ale": [1.9, Vector3(20, -25, -10), Vector3(0, .022, 0), .13, [Vector3(0, -.01, 0), Vector3(0, .02, 0), Vector3(0, .055, 0), .036]],
    &"knife": [1.25, Vector3(0, 20, 42), Vector3(0, .056, 0), .07, [Vector3(0, -.05, 0), Vector3(0, .05, 0), Vector3(0, .16, 0), .011]],
    &"whetstone": [1.35, Vector3(8, 18, -38), Vector3(0, .02, 0), .07, [Vector3(0, -.06, 0), Vector3.ZERO, Vector3(0, .055, 0), .017]],
    &"horseshoe": [1.8, Vector3(10, -16, 14), Vector3(.056, .01, 0), .08, [Vector3(0, -.045, 0), Vector3(.056, .10, 0), Vector3(.112, -.045, 0), .012]],
    &"salve": [2.9, Vector3(24, -20, -8), Vector3.ZERO, .13, [Vector3(0, -.006, 0), Vector3.ZERO, Vector3(0, .008, 0), .034]],
    &"draught": [1.95, Vector3(16, 0, -12), Vector3(0, .030, 0), .12, [Vector3.ZERO, Vector3(0, .02, 0), Vector3(0, .08, 0), .030]],
    &"poppies": [.82, Vector3(12, 0, 14), Vector3(0, .08, 0), .09, [Vector3(0, -.07, 0), Vector3(0, .10, 0), Vector3(0, .19, 0), .055]],
    &"chamomile": [.88, Vector3(12, 0, 14), Vector3(0, .08, 0), .09, [Vector3(0, -.07, 0), Vector3(0, .10, 0), Vector3(0, .19, 0), .050]],
    &"messer": [.44, Vector3(0, 14, 42), Vector3(0, .34, 0), .08, [Vector3(0, -.2, 0), Vector3(0, .1, 0), Vector3(-.03, .88, 0), .022]],
    &"arming": [.44, Vector3(0, 14, 42), Vector3(0, .36, 0), .08, [Vector3(0, -.14, 0), Vector3(0, .1, 0), Vector3(0, .88, 0), .022]],
    &"old": [.44, Vector3(0, 14, 42), Vector3(0, .36, 0), .08, [Vector3(0, -.14, 0), Vector3(0, .1, 0), Vector3(0, .86, 0), .022]],
    &"iron": [.95, Vector3(0, 24, 42), Vector3.ZERO, .08, [Vector3(0, -.2, 0), Vector3.ZERO, Vector3(0, .2, 0), .020]],
    &"shield": [.45, Vector3(8, 162, 0), Vector3.ZERO, .10, [Vector3(0, -.12, 0), Vector3.ZERO, Vector3(0, .12, 0), .20]],
    &"mug": [1.9, Vector3(20, -25, -10), Vector3(0, .016, 0), .13, [Vector3(0, -.01, 0), Vector3(0, .02, 0), Vector3(0, .055, 0), .036]],
    &"sausage": [1.7, Vector3(8, 0, 24), Vector3(-.02, 0, 0), .10, [Vector3(-.05, -.07, 0), Vector3(0, 0, 0), Vector3(-.05, .07, 0), .018]],
    &"bacon": [1.45, Vector3(10, 30, -30), Vector3.ZERO, .11, [Vector3(0, -.06, 0), Vector3.ZERO, Vector3(0, .06, 0), .034]],
    &"venison": [1.05, Vector3(10, 0, -36), Vector3(0, .10, 0), .11, [Vector3(0, -.05, 0), Vector3(0, .10, 0), Vector3(0, .20, 0), .042]],
    &"hide": [.92, Vector3(12, 24, 58), Vector3.ZERO, .11, [Vector3(0, -.13, 0), Vector3.ZERO, Vector3(0, .13, 0), .048]],
    &"pelt": [.92, Vector3(12, 24, 58), Vector3.ZERO, .11, [Vector3(0, -.13, 0), Vector3.ZERO, Vector3(0, .13, 0), .048]],
    &"nettles": [.74, Vector3(12, 0, 14), Vector3(0, .11, 0), .09, [Vector3(0, -.07, 0), Vector3(0, .12, 0), Vector3(0, .25, 0), .060]],
    &"jug": [1.05, Vector3(14, 28, -8), Vector3(.045, -.045, 0), .11, [Vector3(.05, -.17, 0), Vector3(.045, -.045, 0), Vector3(.05, .08, 0), .055]],
    &"bottle": [1.1, Vector3(12, 0, -10), Vector3(0, -.06, 0), .11, [Vector3(0, -.18, 0), Vector3(0, -.06, 0), Vector3(0, .05, 0), .045]],
    &"beaker": [2.3, Vector3(24, -20, -8), Vector3(0, .004, 0), .11, [Vector3(0, -.03, 0), Vector3(0, .004, 0), Vector3(0, .04, 0), .036]],
    &"tankard": [1.4, Vector3(20, 28, -8), Vector3(.045, -.0255, 0), .11, [Vector3(.03, -.11, 0), Vector3(.03, -.035, 0), Vector3(.03, .05, 0), .036]],
    &"goblet": [1.6, Vector3(16, 0, -10), Vector3(0, .02, 0), .11, [Vector3(0, -.05, 0), Vector3(0, .02, 0), Vector3(0, .1, 0), .034]],
    &"bowl": [1.7, Vector3(0, 140, 20), Vector3(.055, 0, 0), .11, [Vector3(.055, -.05, 0), Vector3(.055, 0, 0), Vector3(.055, .05, 0), .04]],
    &"plate": [1.1, Vector3(0, 150, 15), Vector3(.08, 0, 0), .11, [Vector3(.08, -.09, 0), Vector3(.08, 0, 0), Vector3(.08, .09, 0), .05]],
    &"spoon": [1.05, Vector3(0, -60, 38), Vector3(0, .07, 0), .11, [Vector3(0, -.03, 0), Vector3(0, .07, 0), Vector3(0, .18, 0), .018]],
    &"board": [.85, Vector3(0, 150, -35), Vector3(.12, 0, 0), .11, [Vector3(-.03, 0, 0), Vector3(.12, 0, 0), Vector3(.27, 0, 0), .06]],
    &"onion": [2.6, Vector3(18, 20, -8), Vector3(0, .01, 0), .11, [Vector3(0, -.02, 0), Vector3(0, .01, 0), Vector3(0, .03, 0), .032]],
    &"pear": [2.2, Vector3(16, 20, -60), Vector3(0, 0, 0), .11, [Vector3(-.04, 0, 0), Vector3(0, 0, 0), Vector3(.04, 0, 0), .026]],
    &"roll": [1.9, Vector3(60, 20, 10), Vector3(0, 0, 0), .11, [Vector3(0, -.03, 0), Vector3(0, 0, 0), Vector3(0, .03, 0), .036]],
    &"candlestick": [1.3, Vector3(12, 0, 14), Vector3(0, .01, 0), .11, [Vector3(0, -.07, 0), Vector3(0, .01, 0), Vector3(0, .11, 0), .026]],
    &"crock": [1.2, Vector3(14, 0, -8), Vector3(0, -.04, -.056), .11, [Vector3(0, -.12, -.056), Vector3(0, -.04, -.056), Vector3(0, .04, -.056), .06]],
    &"pan": [.55, Vector3(0, -60, 38), Vector3(0, .17, 0), .11, [Vector3(0, -.05, 0), Vector3(0, .17, 0), Vector3(0, .38, 0), .05]],
}

var book: Node3D
var sort := "All"
var kind := &""
var sheet := 0 # which nine of them, when there are more
var over: Variant # what a hand points at on the list
var was := ""
var shown: Node3D
var base := Basis.IDENTITY
var spin := Basis.IDENTITY

func _init(for_: Node3D) -> void:
    book = for_

func many(k: StringName) -> int:
    match k:
        &"bow", &"arrows":
            return int(book.archery.mine())
        &"sword":
            return int(book.combat.mine())
        &"messer", &"arming", &"old":
            return book.things.bag.get(k, 0) + int(book.combat.mine(k))
        &"shield":
            return int(book.shield.mine())
    return book.things.bag.get(k, 0)

func stock(of := "All") -> Array:
    return List.KINDS.keys().filter(func(k: StringName): return many(k) > 0 and not List.KINDS[k].has("wear") and (of == "All" or List.KINDS[k].sort == of))

## The sorts there is anything of.
func sorts() -> Array:
    return ["All"] + List.SORTS.filter(func(s: String): return not stock(s).is_empty())

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/inventory_left.webp"), null, _write_left)
    right.set_page(load("res://book/inventory_right.webp"), null, _write_right)
    was = ""
    refresh()

func close() -> void:
    _hang(&"")

## The nine that are on the page, and how many such pages there are.
func shows() -> Array:
    return stock(sort).slice(sheet * 9, sheet * 9 + 9)

func sheets() -> int:
    return maxi(1, ceili(stock(sort).size() / 9.))

func _arrow(way: int) -> Rect2:
    return Rect2(330. if way < 0 else 600., 1455., 80., 80.)

## Looks again at what there is, as things go in and out while the book lies open.
func refresh() -> void:
    var now := str(stock().map(func(k: StringName): return [k, many(k), _worn(k)]))
    if now == was:
        return
    was = now
    if not sort in sorts():
        sort = "All"
    var have := stock(sort)
    sheet = clampi(sheet, 0, sheets() - 1)
    if not kind in have:
        kind = shows()[0] if have else &""
    _hang(kind)
    book.redraw()

## Where it is, if it is not in the bag.
func _worn(k: StringName) -> String:
    if k == book.combat.weapon:
        return ["", "in your hand", "", "at your hip", ""][book.combat.state]
    if k == &"bow":
        return ["", "in your hand", "", "on your back", ""][book.archery.state]
    if k == &"shield":
        return ["", "in your hand", "at your hip", "", ""][book.shield.state]
    return ""

# ------------------------------------------------------------------ what is written

func _tabs() -> Array:
    var x := 394.7
    var out := []
    for s: String in sorts():
        var w := Pen.wide(s, "bold" if s == sort else "text", 47)
        out.append([s, Rect2(x, 258., w, 66.)])
        x += w + 39.
    return out

func _cell(i: int) -> Rect2:
    return Rect2(FIRST + CELL * Vector2(i % 3, floori(i / 3.)), INNER)

func _write_left(c: Control) -> void:
    for t: Array in _tabs():
        var r: Rect2 = t[1]
        var picked: bool = t[0] == sort
        Pen.write(c, Vector2(r.position.x, 308.), t[0], "bold" if picked else "text", 47, Pen.RED if picked or t[0] == over else Pen.INK)
        if picked:
            c.draw_polyline(PackedVector2Array([Vector2(r.position.x, 322.), Vector2(r.position.x + r.size.x * .3, 325.), Vector2(r.position.x + r.size.x * .7, 321.), Vector2(r.end.x, 323.)]), Pen.RED, 3.4, true)
    var have := shows()
    for i in have.size():
        var k: StringName = have[i]
        var r := _cell(i)
        if k == over:
            c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
        if k == kind:
            c.draw_rect(r, Pen.INK, false, 9.)
            c.draw_rect(r, Pen.GOLD, false, 5.6)
            for corner: Vector2 in [r.position, r.position + Vector2(r.size.x, 0), r.position + Vector2(0, r.size.y), r.end]:
                c.draw_circle(corner, 11., Pen.INK, true, -1., true)
                c.draw_circle(corner, 9.2, Pen.GOLD, true, -1., true)
        Pen.drawing(c, k, r.get_center() + Vector2(0, -31.), 248.)
        var words := List.named(k, many(k))
        var bold := "bold" if k == kind else "text"
        Pen.write(c, Vector2(r.get_center().x, r.position.y + 297.), words, bold, mini(44, int(44. * 284. / Pen.wide(words, bold, 44))), Pen.RED if k == kind else Pen.INK, .5)
    if sheets() > 1:
        Pen.write(c, Vector2(505., 1514.), "%d of %d" % [sheet + 1, sheets()], "ital", 46, Pen.INK, .5)
        for way: int in [-1, 1]:
            var r := _arrow(way)
            var m := r.get_center()
            var on: bool = sheet + way >= 0 and sheet + way < sheets()
            c.draw_colored_polygon(PackedVector2Array([m + Vector2(20. * way, 0), m + Vector2(-14. * way, -20.), m + Vector2(-14. * way, 20.)]), Color(Pen.RED if over is Vector2i and over.x == way else Pen.INK, 1. if on else .25))
    # How one feels, when it is not well.
    var life: Node = book.get_tree().get_first_node_in_group(&"life")
    if life and life.feels():
        Pen.write(c, Vector2(112., 1524.), life.feels(), "ital", 49, Pen.RED)
    # The purse.
    Pen.drawing(c, "coin", Vector2(1042., 1508.), 62.)
    Pen.write(c, Vector2(1080., 1524.), str(book.coins), "bold", 49)

func _write_right(c: Control) -> void:
    if kind == &"":
        Pen.write(c, Vector2(RING.x, 1090.), "Nothing here yet", "ital", 52, Pen.INK, .5)
        return
    var k: Dictionary = List.KINDS[kind]
    var title: String = k.get("one", k.name) if many(kind) == 1 else k.name
    Pen.write(c, Vector2(RING.x, 1060.), title, "title", mini(119, int(119. * 820. / Pen.wide(title, "title", 119))), Pen.INK, .5)
    var worn := _worn(kind)
    Pen.write(c, Vector2(RING.x, 1121.), k.what + (", " + worn if worn else ""), "ital", 49, Pen.RED, .5)
    Pen.tell(c, Vector2(RING.x, 1208.), k.words, "text", 48, 780., 59.)
    c.draw_line(Vector2(200., 1368.), Vector2(960., 1368.), Color(Pen.INK, .7), 1.6, true)
    for x: float in [200., 580., 960.]:
        c.draw_circle(Vector2(x, 1368.), 7., Pen.INK, true, -1., true)
        c.draw_circle(Vector2(x, 1368.), 5.4, Color(Pen.RED, 1.), true, -1., true)
    if k.has("note"):
        Pen.write(c, Vector2(200., 1433.), k.note[0], "text", 47)
        Pen.write(c, Vector2(200. + Pen.wide(k.note[0] + "  ", "text", 47), 1433.), k.note[1], "bold", 48)
    var worth := str(int(k.worth))
    var w := Pen.wide(worth, "bold", 49)
    Pen.write(c, Vector2(960., 1433.), worth, "bold", 49, Pen.INK, 1.)
    Pen.drawing(c, "coin", Vector2(960. - w - 34., 1418.), 54.)
    Pen.write(c, Vector2(960. - w - 74., 1433.), "Worth", "text", 47, Pen.INK, 1.)

# ------------------------------------------------------------------ what can be pointed at

func spot(side: int, at: Vector2) -> Variant:
    if side == 1:
        return "ring" if kind != &"" and at.distance_to(RING) < WIDE else null
    for t: Array in _tabs():
        if (t[1] as Rect2).grow(14.).has_point(at):
            return t[0]
    if sheets() > 1:
        for way: int in [-1, 1]:
            if _arrow(way).grow(14.).has_point(at) and sheet + way >= 0 and sheet + way < sheets():
                return Vector2i(way, 0)
    var have := shows()
    for i in have.size():
        if _cell(i).has_point(at):
            return have[i]
    return null

func hover(side: int, what: Variant) -> void:
    var now: Variant = what if side == 0 else null
    if typeof(now) != typeof(over) or now != over:
        over = now
        book.redraw()

func press(side: int, what: Variant) -> void:
    if side != 0 or what == null:
        return
    if what is StringName:
        kind = what
    elif what is Vector2i:
        sheet += what.x
        kind = shows()[0]
    else:
        sort = what
        sheet = 0
        kind = stock(sort)[0]
    _hang(kind)
    book.redraw()

## What a hand that closes here gets.
func offered(side: int, what: Variant) -> StringName:
    return kind if side == 1 and what is String else (what if what is StringName else &"")

# ------------------------------------------------------------------ what hangs over the page

func _paint(from: String, shine: float) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.shader = preload("shown.gdshader")
    m.set_shader_parameter("albedo", load("res://%s_albedo.jpg" % from))
    if from.begins_with("combat"):
        m.set_shader_parameter("relief", load("res://%s_%s.jpg" % [from, "surface" if from in ["combat/arms", "combat/old"] else "normal"]))
        m.set_shader_parameter("bumps", true)
    m.set_shader_parameter("shine", shine)
    return m

func _hang(k: StringName) -> void:
    if shown:
        shown.queue_free()
        shown = null
    book.leaves[1].cast.visible = k != &""
    if k == &"":
        return
    shown = Node3D.new()
    var parts: Array[Node3D] = []
    var look: ShaderMaterial
    match k:
        &"bow":
            look = _paint("combat/bow", .1)
            look.shader = preload("shown_bow.gdshader")
            parts = [load("res://combat/bow.glb").instantiate()]
        &"arming", &"shield":
            look = _paint("combat/arms", .45 if k == &"arming" else .12)
            parts = [load("res://combat/%s.glb" % ("arming" if k == &"arming" else "round")).instantiate()]
        &"old":
            look = _paint("combat/old", .3)
            parts = [load("res://combat/old.glb").instantiate()]
        &"sword", &"messer":
            look = _paint("combat/%s" % k, .16 if k == &"sword" else .5)
            parts = [load("res://combat/%s.glb" % k).instantiate()]
        &"arrows":
            look = _paint("combat/arrow", .1)
            for i in 3:
                var a: Node3D = load("res://combat/arrow.glb").instantiate()
                a.rotation.y = deg_to_rad([-7., 0., 8.][i])
                a.position = Vector3([.012, 0., -.014][i], .014 * i, 0)
                parts.append(a)
        _:
            look = _paint("things/things", List.KINDS[k].shine)
            if List.KINDS[k].has("ware"):
                look.shader = preload("shown_ware.gdshader")
                look.set_shader_parameter("paint", load("res://things/wares_paint.webp"))
                look.set_shader_parameter("relief", load("res://things/wares_relief.jpg"))
            parts = [Things.model(k, look)]
    look.set_shader_parameter("book_turn", book.global_basis.orthonormalized())
    for p in parts:
        shown.add_child(p)
        for mesh: MeshInstance3D in p.find_children("*", "MeshInstance3D", true, false):
            mesh.material_override = look
            mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
            mesh.extra_cull_margin = .4
    var how: Vector3 = HANGS[k][1]
    base = Basis.from_euler(how * PI / 180., EULER_ORDER_YXZ)
    if k == &"bow":
        base = Basis(Vector3.BACK, deg_to_rad(how.z)) * Basis(Vector3.UP, deg_to_rad(how.y))
    elif k == &"arrows":
        base = Basis(Vector3.BACK, deg_to_rad(20.)) * base
    spin = Basis.IDENTITY
    book.whole.add_child(shown)
    turned()

## Puts it where it hangs, the way it has been turned, and lays its shadow on the page.
func turned() -> void:
    if not shown:
        return
    var h: Array = HANGS[kind]
    var b := (spin * base).scaled(Vector3.ONE * float(h[0]))
    var middle: Vector3 = book.on_page(1, RING, float(h[3]))
    shown.transform = Transform3D(b, middle - b * (h[2] as Vector3))
    var m: ShaderMaterial = book.leaves[1].cast.material
    for i in 3:
        m.set_shader_parameter(["a", "m", "b"][i], book.shadow_of(shown.transform * (h[4][i] as Vector3)))
    m.set_shader_parameter("wide", float(h[4][3]) * float(h[0]) * book.DOTS)
    m.set_shader_parameter("soft", float(h[3]) * book.DOTS * .22)
