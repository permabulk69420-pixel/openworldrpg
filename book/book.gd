extends Node3D
## The book with everything in it. The small menu button on the left controller opens and shuts it. While it is open time
## stands still and the world goes dark behind it. Point at something and pull the trigger to pick it, or reach out and
## touch it. Close the hand on a thing to take it out; the book shuts and it is in your hand.
##
## In the headset the pages are not part of the picture the game draws. The headset lays them in itself, at its own full
## sharpness, through two holes left in the picture (OpenXRCompositionLayerQuad). Without that they are drawn as usual.

const Leaf := preload("leaf.gd")
const PAGE := Vector2(.54, .72) # one page. tools/book_model.py has the same numbers
const TILT := deg_to_rad(5.)
const RIBBONS := ["Inventory", "Armour", "Map", "Quests", "Settings"]
const ARMOUR := 1
const TRADE := 5 # these tabs have no ribbon: one gets there by asking
const CHEST := 6 # or by lifting a lid
const FIRST := .262
const APART := .118
const LONG := .228
const OUT := .026 # how much further out the ribbon of the open page is
const TALL := .0835
const DOTS := 1200. / .54 # to a metre of page
const FAR := .65 # how far from the eyes it opens
const BIG := .90
const DARK := .21 # what is left of the world's light
const OPENS := .50
const SHUTS := .26

@export var world: Node3D
@export var player: Node3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var archery: Node3D
@export var shield: Node3D
@export var things: Node3D
@export var wear: Node
@export var doors: Node3D
@export var forest: AudioStreamPlayer

var controllers: Array[XRController3D]
var whole := Node3D.new() # moved as one
var left: Node3D
var ribbons: Array[Node3D] = []
var leaves: Array[SubViewport] = []
var sheets: Array[MeshInstance3D] = []
var glints: Array[MeshInstance3D] = []
var layers: Array[Node3D] = []
var dots: Array[MeshInstance3D] = []
var tabs := []
var tab := 0
var chart: RefCounted
var quests: RefCounted # quests.gd. Whoever has something to be done puts it in there
var opened := false # or being opened
var much := 0. # how far it is open
var home := Transform3D.IDENTITY
var pressed: Array[bool] = [false, false]
var touching: Array[bool] = [false, false]
var over := [null, null]
var turning := -1 # the hand that turns what hangs over the page
var held := Basis.IDENTITY
var coins: int = preload("res://things/list.gd").COINS
var trade: RefCounted
var stow: RefCounted
var voice := AudioStreamPlayer.new()
var looked := 0.
signal closed

func _ready() -> void:
    process_mode = Node.PROCESS_MODE_ALWAYS
    process_priority = 13
    controllers = hands.controllers
    controllers[0].button_pressed.connect(func(button: StringName):
        if button == &"menu_button":
            toggle())
    add_child(voice)
    voice.max_polyphony = 2
    add_child(whole)
    whole.visible = false
    var paint := ShaderMaterial.new()
    paint.shader = preload("cover.gdshader")
    paint.set_shader_parameter("paint", load("res://book/book_paint.jpg"))
    var model: Node3D = load("res://book/book.glb").instantiate()
    whole.add_child(model)
    for mesh: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = paint
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    left = model.find_child("Left", true, false)
    for name_: String in RIBBONS:
        ribbons.append(model.find_child("Ribbon" + name_, true, false))
    for side in 2:
        var leaf: SubViewport = Leaf.new()
        add_child(leaf)
        leaves.append(leaf)
        var look := ShaderMaterial.new()
        look.shader = preload("cover.gdshader")
        sheets.append(_quad(side, 0., look))
        var gold := ShaderMaterial.new()
        gold.shader = preload("glint.gdshader")
        glints.append(_quad(side, .0012, gold))
        var dot := MeshInstance3D.new()
        var round_ := QuadMesh.new()
        round_.size = Vector2.ONE * .015
        dot.mesh = round_
        var m := ShaderMaterial.new()
        m.shader = preload("dot.gdshader")
        dot.material_override = m
        dot.visible = false
        whole.add_child(dot)
        dots.append(dot)
    chart = preload("chart.gd").new(self)
    quests = preload("quests.gd").new(self)
    trade = preload("trade.gd").new(self)
    stow = preload("stow.gd").new(self)
    tabs = [preload("inventory.gd").new(self), preload("armour.gd").new(self), chart, quests, preload("settings.gd").new(self), trade, stow]
    if XRServer.find_interface("OpenXR") and XRServer.find_interface("OpenXR").is_initialized():
        for side in 2:
            var layer := OpenXRCompositionLayerQuad.new()
            layer.layer_viewport = leaves[side]
            layer.enable_hole_punch = true
            layer.sort_order = -1 - side
            layer.visible = false
            layer.process_mode = Node.PROCESS_MODE_ALWAYS # the hole gets its size while time stands still
            layer.set("XR_FB_composition_layer_settings/manual/supersampling_mode", 1)
            get_parent().add_child.call_deferred(layer)
            layers.append(layer)

## The page's own frame: x across it, y up, z out of it.
static func frame(side: int) -> Basis:
    var x := Vector3(cos(TILT), 0, sin(TILT) * (1. if side else -1.))
    return Basis(x, Vector3.UP, x.cross(Vector3.UP))

## A spot on a page, in dots from its upper left corner, and so far over it.
func on_page(side: int, at: Vector2, high := 0.) -> Vector3:
    var f := frame(side)
    var across := at.x / DOTS - (0. if side else PAGE.x)
    return f * Vector3(across, PAGE.y / 2. - at.y / DOTS, high)

## Where on the right page the shadow of a point falls, with the lamp up on the left.
func shadow_of(p: Vector3) -> Vector2:
    var q := frame(1).inverse() * p
    return Vector2(q.x + q.z * .55, PAGE.y / 2. - q.y + q.z * .66) * DOTS

func _quad(side: int, high: float, look: Material) -> MeshInstance3D:
    var node := MeshInstance3D.new()
    var quad := QuadMesh.new()
    quad.size = PAGE
    node.mesh = quad
    node.material_override = look
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    node.transform = Transform3D(frame(side), on_page(side, Vector2(600., 800.), high))
    (whole if side else left).add_child(node)
    return node

func _unhandled_key_input(event: InputEvent) -> void:
    if event is InputEventKey and event.keycode == KEY_TAB and event.pressed and not event.echo:
        toggle()

func _sound(what: String, loud := -7.) -> void:
    voice.stream = load("res://book/sound/%s.wav" % what)
    voice.volume_db = loud
    voice.play()

func toggle() -> void:
    if opened:
        shut()
    elif much == 0. and not doors.busy and doors.hand < 0:
        _open()

## Opens it at what lies in a chest.
func look_into(inside: Dictionary) -> void:
    if opened or much > 0.:
        return
    stow.stock = inside
    tabs[tab].close()
    tab = CHEST
    _open()

func stowed() -> void:
    _sound("leaf_%d" % (randi() % 3), -12.)

## Opens it at what somebody has to sell. `who` is one of talk/folk.gd, `stock` what is left of it.
func trade_with(who: Dictionary, stock: Dictionary) -> void:
    if opened or much > 0.:
        return
    trade.who = who
    trade.stock = stock
    tabs[tab].close()
    tab = TRADE
    _open()

func chink() -> void:
    _sound("coins_%d" % (randi() % 2), -4.)

# ------------------------------------------------------------------ opening and shutting

func _open() -> void:
    opened = true
    get_tree().paused = true
    for who in [combat, archery, shield, things]:
        who.still = true
    if forest:
        forest.volume_db -= 9.
    _place()
    whole.visible = true
    var laid_in: bool = not layers.is_empty() and layers[0].is_natively_supported()
    for side in 2:
        leaves[side].render_target_update_mode = SubViewport.UPDATE_ALWAYS
        sheets[side].visible = not laid_in
        if laid_in:
            layers[side].visible = true
        else:
            (sheets[side].material_override as ShaderMaterial).set_shader_parameter("paint", leaves[side].get_texture())
    _turn_to(tab)
    pressed = [true, true] # a trigger that is held already does not count
    touching = [true, true]
    _sound("open", -2.)

func shut() -> void:
    if not opened:
        return
    opened = false
    turning = -1
    for i in 2:
        hands.points[i] = false
        dots[i].visible = false
    _sound("shut", -2.)

func _gone() -> void:
    whole.visible = false
    # Godot 4.7 falls over later if one of these is hidden again, so they are put away small and deep under the ground.
    for layer in layers:
        layer.quad_size = Vector2.ONE * .01
        layer.position = Vector3.DOWN * 50.
    tabs[tab].close()
    if tab >= TRADE:
        tab = 0
    for leaf in leaves:
        leaf.render_target_update_mode = SubViewport.UPDATE_DISABLED
    if forest:
        forest.volume_db += 9.
    for who in [combat, archery, shield, things]:
        who.still = false
    get_tree().paused = false
    closed.emit()

## In front of the eyes and a little below them. With a wall in the way it is nearer and smaller, so that it looks the same.
func _place() -> void:
    var eye := head.global_position
    var ahead := -head.global_basis.z
    if Vector2(ahead.x, ahead.z).length() < .35:
        ahead = head.global_basis.y * (1. if ahead.y < 0. else -1.)
    ahead = Vector3(ahead.x, 0, ahead.z).normalized()
    var way := (ahead + Vector3.DOWN * .15).normalized()
    var x := ahead.cross(Vector3.UP).normalized()
    var y := x.cross(way)
    var room := 1.
    for u: float in [-.52, 0., .40, .74]:
        for v: float in [-.36, 0., .36]:
            var to := (way * FAR + x * u * BIG + y * v * BIG) * 1.14
            var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(eye, eye + to, 9))
            if not hit.is_empty():
                room = minf(room, hit.position.distance_to(eye) / to.length())
    room = maxf(room, .42)
    # The ribbons count for a little, so it sits a touch to the left.
    home = Transform3D(Basis(x, y, -way).scaled(Vector3.ONE * BIG * room), eye + (way * FAR - x * .045) * room)
    global_transform = home
    var turn := Basis(x, y, -way)
    for g in glints:
        (g.material_override as ShaderMaterial).set_shader_parameter("book_turn", turn)
    for paint: ShaderMaterial in _lamplit():
        paint.set_shader_parameter("book_turn", turn)
    for layer in layers:
        layer.quad_size = PAGE * BIG * room

func _turn_to(n: int) -> void:
    if n != tab:
        tabs[tab].close()
        _sound("leaf_%d" % (randi() % 3))
    tab = n
    turning = -1
    over = [null, null]
    tabs[tab].open(leaves[0], leaves[1])
    for side in 2:
        var page: String = [["inventory_left", "inventory_right"], ["armour_left", "armour_right"], ["valley", "town"], ["quests", "quests_right"], ["settings", "settings_right"], ["wares", "yours"], ["chest", "yours"]][tab][side]
        (glints[side].material_override as ShaderMaterial).set_shader_parameter("gold", load("res://book/%s_gold.webp" % page))

## What of you the lamp over the book falls on.
func _lamplit() -> Array:
    return [hands.hands[0].paint, hands.hands[1].paint] + player.get_node("Body").paints

func rustle() -> void:
    voice.stream = load("res://combat/sound/grab.wav")
    voice.volume_db = -9.
    voice.play()

func redraw() -> void:
    for leaf in leaves:
        leaf.ink.queue_redraw()

func _process(delta: float) -> void:
    if not opened and much == 0.:
        looked -= delta
        if looked < 0. and not doors.room:
            looked = .3
            chart.look_about(player.global_position)
        return
    much = move_toward(much, 1. if opened else 0., delta / (OPENS if opened else SHUTS))
    _move()
    if much == 0.:
        _gone()
        return
    if not opened or much < 1.:
        return
    tabs[tab].refresh()
    for i in 2:
        _hand(i)

## It rises into view while the cover swings open.
func _move() -> void:
    var e := smoothstep(0., 1., much)
    left.rotation.y = lerpf(PI - 2. * TILT - .02, 0., smoothstep(.12, 1., much))
    whole.transform = Transform3D(Basis(Vector3.RIGHT, (1. - e) * -.5), Vector3(lerpf(-.22, 0., e), (1. - e) * -.20, (1. - e) * -.10))
    for side in layers.size():
        layers[side].global_transform = sheets[side].global_transform.orthonormalized()
    RenderingServer.global_shader_parameter_set(&"dim", lerpf(1., DARK, smoothstep(0., .7, much)))
    for paint: ShaderMaterial in _lamplit():
        paint.set_shader_parameter("by_lamp", e)
    for g in glints:
        (g.material_override as ShaderMaterial).set_shader_parameter("much", smoothstep(.85, 1., much))
    for n in ribbons.size():
        ribbons[n].visible = tab < TRADE
        var back := 0. if n == tab else (OUT * .55 if over[0] is int and over[0] == n or over[1] is int and over[1] == n else OUT)
        ribbons[n].position.x = lerpf(ribbons[n].position.x, -back - LONG * .8 * (1. - smoothstep(.55, 1., much)), .25 if much == 1. else 1.)
        ribbons[n].position.z = ribbons[n].position.x * tan(TILT) # it stays under the page

# ------------------------------------------------------------------ hands

## What this hand points at or touches: which page (or 2 for a ribbon), where on it, what is there, and where the dot goes.
func _aim(i: int) -> Dictionary:
    var tip := whole.to_local(hands.hands[i].index_tip())
    var way: Vector3 = (whole.global_basis.inverse() * (-(controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z)).normalized()
    var best := {}
    for n in ribbons.size() if tab < TRADE else 0:
        var z := PAGE.x * sin(TILT) - .012
        var t := (z - tip.z) / way.z if way.z < -.05 else -1.
        var close := absf(tip.z - z) < .045
        var p := tip if close else tip + way * t
        if (close or t > 0.) and p.x > PAGE.x + .004 and p.x < PAGE.x + LONG and absf(p.y - (FIRST - APART * n)) < TALL * .5:
            return {"side": 2, "what": n, "at": Vector2.ZERO, "dot": Vector3(p.x, p.y, z + .012), "turn": Basis.IDENTITY, "touch": close and tip.z - z < .012}
    for side in 2:
        var f := frame(side)
        var q := f.inverse() * tip
        var w := f.inverse() * way
        var close := q.z < .06 and q.z > -.09
        if not close and (w.z > -.05 or q.z < 0.):
            continue
        var p := q if close else q - w * (q.z / w.z)
        var at := Vector2(p.x + (0. if side else PAGE.x), PAGE.y / 2. - p.y) * DOTS
        if at.x < 0. or at.y < 0. or at.x > 1200. or at.y > 1600.:
            continue
        best = {"side": side, "what": tabs[tab].spot(side, at), "at": at, "dot": f * Vector3(p.x, p.y, .003), "turn": f, "touch": close and q.z < .010}
    return best

func _hand(i: int) -> void:
    var dot := dots[i]
    if turning == i:
        if controllers[i].get_float(&"trigger") < .35:
            turning = -1
            pressed[i] = false
        else:
            var now := whole.global_basis.orthonormalized().inverse() * controllers[i].global_basis.orthonormalized()
            var q := (now * held.inverse()).get_rotation_quaternion()
            held = now
            if q.get_angle() > .0005:
                tabs[tab].spin = (Basis(q.get_axis(), q.get_angle() * 1.7) * tabs[tab].spin).orthonormalized()
                tabs[tab].turned()
    var free: bool = carry.seen[i] and carry.holds[i] == &""
    var aim := _aim(i) if free and turning != i else {}
    hands.points[i] = free and not aim.is_empty()
    dot.visible = not aim.is_empty()
    var what: Variant = aim.get("what")
    if typeof(what) != typeof(over[i]) or what != over[i]:
        over[i] = what
        if what != null:
            carry.buzz(i, .10, .015)
        # The list shows what either hand points at.
        var other: Variant = over[1 - i]
        tabs[tab].hover(aim.get("side", 1) if what != null else 0, what if what != null else (other if not other is int else null))
    if aim.is_empty():
        pressed[i] = true
        touching[i] = true
        return
    dot.transform = Transform3D(aim.turn, aim.dot)
    var trigger := controllers[i].get_float(&"trigger")
    var now := trigger > (.35 if pressed[i] else .6)
    var fresh: bool = now and not pressed[i] or aim.touch and not touching[i]
    pressed[i] = now
    touching[i] = aim.touch
    (dot.material_override as ShaderMaterial).set_shader_parameter("press", trigger)
    if carry.just[i] and tab == 0 and aim.side < 2:
        var kind: StringName = tabs[0].offered(aim.side, what)
        if kind != &"" and tabs[0].List.KINDS[kind].has("wear"):
            _turn_to(ARMOUR)
            tabs[ARMOUR].lift(kind, i)
        elif kind != &"":
            _take(kind, i)
        return
    if carry.just[i] and tab == ARMOUR and aim.side < 2:
        var kind: StringName = tabs[ARMOUR].offered(aim.side, what)
        if kind != &"" and tabs[ARMOUR].lifted == &"":
            tabs[ARMOUR].lift(kind, i)
        return
    if not fresh or what == null:
        return
    carry.buzz(i, .35, .03)
    if aim.side == 2:
        if what != tab:
            _turn_to(what)
    elif what is String and what == "ring":
        if not aim.touch:
            turning = i
            held = whole.global_basis.orthonormalized().inverse() * controllers[i].global_basis.orthonormalized()
    else:
        if not (tab >= TRADE and what is String) and tab != ARMOUR:
            _sound("leaf_2", -16.)
        tabs[tab].press(aim.side, what)

## Out of the book, into this hand.
func _take(kind: StringName, i: int) -> void:
    match kind:
        &"bow":
            archery.hand_over(i)
        &"arrows":
            archery.give(i)
        &"sword", &"messer", &"arming", &"old":
            combat.hand_over(i, kind)
        &"shield":
            shield.hand_over(i)
        _:
            things.take(kind, i)
    if carry.holds[i] != &"":
        shut()

## Where you are and which way you look, for the map. In a house that is at its door.
func standing() -> Transform3D:
    if doors.room:
        return Transform3D(Basis.looking_at(-doors.inside.out), doors.inside.stand)
    return Transform3D(head.global_basis, player.global_position)
