extends RefCounted
## What you can wear lies on the left page with your weapons, and on the right you stand yourself, with a place for each beside you. Point
## at something and pull the trigger to put it on, and again to take it off, or take hold of it and let go of it on the other page.

const Pen := preload("pen.gd")
const List := preload("res://things/list.gd")
const FIRST := Vector2(206.7, 312.)
const CELL := Vector2(235., 288.)
const INNER := Vector2(225., 278.)
const WIDTH := 4
const MOST := 12
const SIZE := 150. # tools/book_art.py paints the places
const PLACES := {&"head": ["Head", Vector2(140., 150.), &"helmet"], &"torso": ["Torso", Vector2(140., 412.), &"tunic"], &"hands": ["Gloves", Vector2(140., 674.), &"gloves"], &"legs": ["Legs", Vector2(140., 936.), &"hose"], &"feet": ["Boots", Vector2(140., 1198.), &"boots"],
    &"neck": ["Necklace", Vector2(870., 150.), &"necklace"], &"wrist": ["Bracelet", Vector2(870., 412.), &"bracelet"], &"sword": ["Sword", Vector2(870., 674.), &"old"], &"shield": ["Shield", Vector2(870., 936.), &"shield"], &"bow": ["Bow", Vector2(870., 1198.), &"bow"]}
const CARRIED := {&"sword": &"sword", &"messer": &"sword", &"arming": &"sword", &"old": &"sword", &"shield": &"shield", &"bow": &"bow"} # where what is not worn goes
const STANDS := Vector2(566., 1425.) # his feet
const HIM := Rect2(320., 300., 520., 1150.)
const BIG := .272
const OVER := .055 # how far before the page
const ARMS := {&"sword": .16, &"messer": .5, &"arming": .45, &"old": .3} # what hangs at the hip, and how it shines

var book: Node3D
var pick := &"" # what is told about below the list
var over: Variant
var aimed := -1 # the page it is on
var was := ""
var him: Node3D
var pieces := {} # his meshes, by what they show
var paints: Array[ShaderMaterial] = []
var arms: Array[Node3D] = []
var skeleton: Skeleton3D
var spin := Basis.IDENTITY
var turn := deg_to_rad(8.)
var lifted := &"" # what a hand has taken hold of
var hand := -1
var card := MeshInstance3D.new()

func _init(for_: Node3D) -> void:
    book = for_
    var quad := QuadMesh.new()
    quad.size = Vector2.ONE * .115
    card.mesh = quad
    var look := ShaderMaterial.new()
    look.shader = preload("sketch.gdshader")
    card.material_override = look
    card.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    card.visible = false
    book.whole.add_child(card)

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/armour_left.webp"), null, _write_left)
    right.set_page(load("res://book/armour_right.webp"), null, _write_right)
    was = ""
    over = null
    turn = deg_to_rad(8.)
    if not him:
        _make()
    him.visible = true
    for p in paints:
        p.set_shader_parameter("book_turn", book.global_basis.orthonormalized())
    book.leaves[1].cast.visible = true
    turned()
    refresh()

func close() -> void:
    _drop()
    if him:
        him.visible = false
    book.leaves[1].cast.visible = false

func have() -> Array:
    var clothes := List.KINDS.keys().filter(func(k: StringName): return List.KINDS[k].has("wear") and book.tabs[0].many(k) > 0)
    return (clothes + CARRIED.keys().filter(func(k: StringName): return book.tabs[0].many(k) > 0)).slice(0, MOST)

# ------------------------------------------------------------------ what is worn, and what is carried

static func place_of(k: StringName) -> StringName:
    return CARRIED.get(k, List.KINDS[k].get("wear", &""))

func on(place: StringName) -> StringName:
    match place:
        &"sword":
            return book.combat.weapon if book.combat.state in [book.combat.HIP, book.combat.HELD] else &""
        &"shield":
            return &"shield" if book.shield.state in [book.shield.SIDE, book.shield.HELD] else &""
        &"bow":
            return &"bow" if book.archery.state in [book.archery.BACK, book.archery.HELD] else &""
    return book.wear.on.get(place, &"")

func has_on(k: StringName) -> bool:
    return on(place_of(k)) == k

func put_on(k: StringName) -> void:
    match place_of(k):
        &"sword":
            book.combat.hang(k)
        &"shield":
            book.shield.hang(true)
        &"bow":
            book.archery.hang(true)
        _:
            book.wear.put_on(k)

func take_off(place: StringName) -> bool:
    if on(place) == &"":
        return false
    match place:
        &"sword":
            book.combat.unhang()
        &"shield":
            book.shield.hang(false)
        &"bow":
            book.archery.hang(false)
        _:
            return book.wear.take_off(place)
    return true

func refresh() -> void:
    if lifted != &"":
        _drag()
    var now := str([book.wear.on, have().map(func(k: StringName): return [k, has_on(k), book.tabs[0].many(k)]), book.coins])
    if now == was:
        return
    was = now
    if not pick in have():
        pick = have()[0]
    _dress()
    _arm()
    book.redraw()

# ------------------------------------------------------------------ what is written

func _cell(i: int) -> Rect2:
    return Rect2(FIRST + CELL * Vector2(i % WIDTH, floori(i / float(WIDTH))), INNER)

func _write_left(c: Control) -> void:
    var list := have()
    for i in list.size():
        var k: StringName = list[i]
        var r := _cell(i)
        var bold := "bold" if k == pick else "text"
        if k == over and aimed == 0:
            c.draw_rect(r.grow(-6.), Color(.62, .36, .08, .13))
        if k == pick:
            c.draw_rect(r, Pen.INK, false, 8.)
            c.draw_rect(r, Pen.GOLD, false, 5.)
        if k != lifted:
            Pen.drawing(c, k, r.get_center() + Vector2(0, -20.), 172.)
        var words := List.named(k, book.tabs[0].many(k))
        Pen.write(c, Vector2(r.get_center().x, r.position.y + 246.), words, bold, mini(38, int(38. * 216. / Pen.wide(words, bold, 38))), Pen.RED if k == pick else Pen.INK, .5)
        if has_on(k):
            Pen.write(c, r.position + Vector2(215., 32.), "worn" if List.KINDS[k].has("wear") else "on you", "ital", 32, Pen.RED, 1.)
    c.draw_line(Vector2(250., 1212.), Vector2(1090., 1212.), Color(Pen.INK, .7), 1.6, true)
    if pick == &"":
        return
    var k: Dictionary = List.KINDS[pick]
    var title: String = k.get("one", k.name)
    Pen.write(c, Vector2(250., 1300.), title, "title", mini(84, int(84. * 640. / Pen.wide(title, "title", 84))))
    Pen.write(c, Vector2(1090., 1296.), PLACES[place_of(pick)][0], "ital", 46, Pen.RED, 1.)
    Pen.tell(c, Vector2(250., 1366.), k.words, "text", 44, 840., 52., Pen.INK, 0.)
    Pen.drawing(c, "coin", Vector2(1042., 1476.), 58.)
    Pen.write(c, Vector2(1080., 1492.), str(int(k.worth)), "bold", 47)

func _write_right(c: Control) -> void:
    for slot: StringName in PLACES:
        var p: Array = PLACES[slot]
        var r := Rect2(p[1], Vector2.ONE * SIZE)
        var k := on(slot)
        if over is StringName and over == slot and aimed == 1:
            c.draw_rect(r, Color(.62, .36, .08, .16))
        # The place that the thing goes to which is picked, or is in the hand.
        var goes: StringName = lifted if lifted != &"" else pick
        if goes != &"" and place_of(goes) == slot and not has_on(goes):
            c.draw_rect(r.grow(1.), Pen.GOLD, false, 7.)
        var full := k != &"" and k != lifted
        c.draw_texture_rect(Pen.keep("res://book/drawn/%s.webp" % (k if k != &"" else p[2])), Rect2(r.get_center() - Vector2.ONE * 65., Vector2.ONE * 130.), false, Color(1, 1, 1, 1. if full else .17))
        Pen.write(c, Vector2(r.get_center().x, r.end.y + 42.), p[0], "bold" if full else "text", 39, Pen.INK if full else Color(Pen.INK, .62), .5)
    Pen.write(c, Vector2(580., 150.), "You go down after", "ital", 39, Pen.INK, .5)
    for l: Array in [["Head", &"head", 336.], ["Body", &"body", 602.]]:
        var n: int = book.wear.stands(l[1])
        Pen.write(c, Vector2(l[2], 208.), l[0], "text", 43)
        Pen.write(c, Vector2(l[2] + 98., 208.), "%d hit%s" % [n, "" if n == 1 else "s"], "bold", 43, Pen.RED)

# ------------------------------------------------------------------ what can be pointed at

func spot(side: int, at: Vector2) -> Variant:
    if side == 0:
        var list := have()
        for i in list.size():
            if _cell(i).has_point(at):
                return list[i]
        return null
    for slot: StringName in PLACES:
        if Rect2(PLACES[slot][1], Vector2.ONE * SIZE).grow(8.).has_point(at):
            return slot
    return "ring" if HIM.has_point(at) else null

func hover(side: int, what: Variant) -> void:
    if side == aimed and typeof(what) == typeof(over) and what == over:
        return
    over = what
    aimed = side
    if lifted == &"":
        var k := offered(side, what)
        if k != &"":
            pick = k
    book.redraw()

func press(side: int, what: Variant) -> void:
    if not what is StringName or lifted != &"":
        return
    if side == 1:
        if not take_off(what):
            return
    elif has_on(what):
        if not take_off(place_of(what)):
            return
    else:
        put_on(what)
    pick = what if side == 0 else pick
    book.rustle()

## What a hand that closes here gets hold of.
func offered(side: int, what: Variant) -> StringName:
    if not what is StringName:
        return &""
    return what if side == 0 else on(what)

# ------------------------------------------------------------------ from one page to the other

func lift(kind: StringName, i: int) -> void:
    lifted = kind
    pick = kind
    hand = i
    book.carry.buzz(i, .3, .03)
    book.rustle()
    (card.material_override as ShaderMaterial).set_shader_parameter("drawing", Pen.keep("res://book/drawn/%s.webp" % kind))
    card.visible = true
    _drag()
    book.redraw()

func _drag() -> void:
    var palm: Transform3D = book.hands.hands[hand].global_transform
    var at: Vector3 = book.whole.to_local(palm * Vector3(0, .01, -.06))
    card.transform = Transform3D(Basis.IDENTITY, at + Vector3(0, .03, .01))
    if book.carry.closed[hand] or not book.carry.seen[hand]:
        return
    var aim: Dictionary = book._aim(hand)
    var kind := lifted
    var i := hand
    _drop()
    var side: int = aim.get("side", -1)
    if side == 1 and not has_on(kind):
        put_on(kind)
    elif side == 0 and has_on(kind):
        take_off(place_of(kind))
    else:
        return
    book.carry.buzz(i, .4, .04)
    book.rustle()

func _drop() -> void:
    lifted = &""
    hand = -1
    card.visible = false
    was = ""

# ------------------------------------------------------------------ he himself

func _look(from: String, shine: float) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.shader = preload("shown.gdshader")
    m.set_shader_parameter("albedo", load("res://people/%s_albedo.jpg" % from))
    m.set_shader_parameter("relief", load("res://people/%s_normal.jpg" % from))
    m.set_shader_parameter("bumps", true)
    m.set_shader_parameter("shine", shine)
    paints.append(m)
    return m

func _make() -> void:
    him = load("res://people/you_head.glb").instantiate()
    book.whole.add_child(him)
    skeleton = him.find_children("*", "Skeleton3D", true, false)[0]
    var hair := ShaderMaterial.new()
    hair.shader = preload("shown_hair.gdshader")
    hair.set_shader_parameter("albedo", load("res://people/you_head_hair.png"))
    paints.append(hair)
    for from: String in ["you_head", "you", "you_armour"]:
        var look := _look(from, .10)
        var model: Node3D = him if from == "you_head" else load("res://people/%s.glb" % from).instantiate()
        for mesh: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
            var what := StringName(mesh.name)
            if from == "you" and what == &"skin":
                continue # the neck of the body without a head
            for i in mesh.mesh.get_surface_count():
                var made := mesh.mesh.surface_get_material(i)
                mesh.set_surface_override_material(i, hair if made and "hair" in made.resource_name else look)
            mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
            mesh.extra_cull_margin = 1.
            mesh.lod_bias = 8.
            if model != him:
                mesh.get_parent().remove_child(mesh)
                mesh.owner = null
                skeleton.add_child(mesh)
                mesh.skeleton = NodePath("..")
            if not pieces.has(what):
                pieces[what] = []
            pieces[what].append(mesh)
        if model != him:
            model.free()
    var moves: AnimationPlayer = him.find_children("*", "AnimationPlayer", true, false)[0]
    moves.get_animation("stands").loop_mode = Animation.LOOP_LINEAR
    moves.play("stands")

func _dress() -> void:
    var on: Array = book.wear.on.values() + [&"skin", &"hatted" if book.wear.on.has(&"head") else &"hair"]
    if not book.wear.on.has(&"hands"):
        on.append(&"bare")
    for what: StringName in pieces:
        for mesh: MeshInstance3D in pieces[what]:
            mesh.visible = what in on

## The sword at his hip, the shield and the bow, where you carry them yourself.
func _arm() -> void:
    for a in arms:
        a.queue_free()
    arms.clear()
    var hung := []
    if on(&"sword") != &"" and ARMS.has(book.combat.weapon):
        var side := 1. if book.combat.hip == 0 else -1.
        var way := Vector3(.30 * side, -.86, -.34).normalized()
        var x := Vector3(1, .1 * side, 0).cross(way).normalized()
        hung.append(["combat/%s" % book.combat.weapon, "combat/%s" % ("arms" if book.combat.weapon == &"arming" else book.combat.weapon), ARMS[book.combat.weapon], Transform3D(Basis(x, way, x.cross(way)), Vector3(.215 * side, .98, .06)), "pelvis"])
    if on(&"bow") != &"":
        var bow := Basis(Vector3.BACK, deg_to_rad(24.)) * Basis(Vector3.UP, PI / 2.)
        hung.append(["combat/bow", "combat/bow", .1, Transform3D(bow, Vector3(-.02, 1.20, -.20)), "spine_03"])
    if on(&"shield") != &"":
        var side := 1. if book.shield.side == 0 else -1.
        hung.append(["combat/round", "combat/arms", .12, Transform3D(Basis(Vector3.UP, (-PI / 2. if side > 0. else PI / 2.)), Vector3(.27 * side, .92, -.04)), "pelvis"])
    for h: Array in hung:
        var look: ShaderMaterial = book.tabs[0]._paint(h[1], h[2])
        look.set_shader_parameter("book_turn", book.global_basis.orthonormalized())
        if "bow" in h[0]:
            look.shader = preload("shown_bow.gdshader")
        var model: Node3D = load("res://%s.glb" % h[0]).instantiate()
        for mesh: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
            mesh.material_override = look
            mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        var at := BoneAttachment3D.new()
        at.bone_name = h[4]
        skeleton.add_child(at)
        at.add_child(model)
        model.transform = skeleton.get_bone_global_rest(skeleton.find_bone(h[4])).affine_inverse() * h[3]
        arms.append(at)

## He only turns on his feet.
func turned() -> void:
    turn += spin.get_euler().y
    spin = Basis.IDENTITY
    var b: Basis = book.frame(1) * Basis(Vector3.RIGHT, deg_to_rad(4.)) * Basis(Vector3.UP, turn)
    him.transform = Transform3D(b.scaled(Vector3.ONE * BIG), book.on_page(1, STANDS, OVER))
    var m: ShaderMaterial = book.leaves[1].cast.material
    for i in 3:
        m.set_shader_parameter(["a", "m", "b"][i], book.shadow_of(him.transform * Vector3(0, [.06, .9, 1.68][i], 0)))
    m.set_shader_parameter("wide", .13 * BIG * book.DOTS)
    m.set_shader_parameter("soft", OVER * book.DOTS * .40)
