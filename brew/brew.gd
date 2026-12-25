extends Node3D
## Brewing, at the bench in the herb shop. What you have picked lies in the bowls. Take a handful, drop it in the mortar and
## grind it; tip the mortar out over the pan, set the pan on the coals, and when it has boiled long enough dip a flask in it.
## The book on the bench says what goes in, and ticks off what has been done.

const List := preload("res://things/list.gd")
const Pen := preload("res://book/pen.gd")
const Fire := preload("res://world/fire.gd")
const Paint := preload("res://things/thing.gdshader")

const ROOM := "herb_shop"
const HERBS: Array[StringName] = [&"poppies", &"chamomile", &"nettles", &"herbs"] # one to a bowl
# What each does to the colour of a paste or of the water.
const TINTS := {&"poppies": Vector3(.60, .085, .075), &"chamomile": Vector3(.86, .74, .34), &"nettles": Vector3(.20, .34, .12), &"herbs": Vector3(.58, .52, .15)}
# How many handfuls of each, and whether they have to be ground.
const NEEDS := {&"poppies": [2, true], &"chamomile": [1, false]}
const MAKES := &"draught"

signal filled # a flask of it

const FILLS := 2 # flasks to a pan
const DONE := Vector3(.36, .018, .030) # the colour it has then
const SPOILT := Vector3(.17, .14, .085)
const WATER := Vector3(.115, .118, .095)
const BOILS := 9. # seconds on the coals before it boils
const COOKS := 13. # and how long it has to
const REACH := .11
const MOST := 5 # handfuls in the mortar, or in the pan

# The hollow of the mortar is a part of a ball, and so is the head of the pestle.
const BALL := Vector3(0, .1002, 0)
const HOLLOW := .0602
const HEAD := .021
const DOWN := .104 # from where the pestle is held to the middle of its head
const FLOOR := .040
const RIM := .105
const MOUTH := .068 # the pan's
const BRIM := .125
const FULL := .100 # how high the water stands in it
const GRIP := Vector3(.19, .125, 0) # the middle of its handle

@export var doors: Node3D
@export var things: Node3D
@export var carry: Node3D
@export var hands: Node3D
@export var head: Node3D
@export var combat: Node3D

class Piece: # something that is taken up and put back
    var node: Node3D
    var paint: ShaderMaterial
    var home: Transform3D
    var hand := -1
    var off: Transform3D # how it lies to the hand that has it
    var shadow: MeshInstance3D

class Handful:
    var kind: StringName
    var node: Node3D
    var paint: ShaderMaterial
    var hand := -1
    var speed := Vector3.ZERO
    var into := "" # what it is falling into
    var time := 0.

var here := false # in the shop
var made := false
var place: Dictionary
var laid := 0. # the herbs have been laid out
var mortar: Piece
var pestle: Piece
var pan: Piece
var heaps := {}
var paints := {}
var shown := {} # how full each bowl looks
var flying: Array[Handful] = []
var flasks: Array[Node3D] = []
var flask_paint: ShaderMaterial
var mash: MeshInstance3D
var powder: MeshInstance3D
var in_mortar: Array[StringName] = []
var ground := 0.
var in_pan: Array = [] # of [kind, was it ground]
var full := 1. # the pan
var warm := 0.
var cooked := 0.
var brewed := false
var filling := false
var spilt := 0. # how much of the mortar has been tipped out, and how much of that into the pan
var caught := 0.
var on_fire := false
var in_hollow := false # the pestle's head
var last := Vector3.ZERO
var rubbed := 0.
var fast := 0.
var near: Array[String] = ["", ""]
var fire: Node3D
var water: MeshInstance3D
var water_paint: ShaderMaterial
var steam: CPUParticles3D
var crumbs: CPUParticles3D
var stream: CPUParticles3D
var pages := SubViewport.new()
var ink := Control.new()
var leaves: Array[ShaderMaterial] = []
var written := ""
var boil := AudioStreamPlayer3D.new()
var voices: Array[AudioStreamPlayer3D] = []

func _ready() -> void:
    process_priority = 13
    visible = false
    doors.went.connect(_went)
    things.changed.connect(func() -> void: written = "")

func _went(where: String) -> void:
    here = where == ROOM and doors.room.places.get("brew") != null
    visible = here
    laid = 0.
    for i in 2:
        near[i] = ""
    if here:
        place = doors.room.places.brew
        global_transform = doors.room.global_transform
        if not made:
            _make()
        for k: StringName in HERBS:
            shown[k] = 0.
        fire.process_mode = Node.PROCESS_MODE_INHERIT
        boil.play()
    elif made:
        # What was in the hands stays behind.
        for i in 2:
            if carry.holds[i] == &"brew":
                _let_go(i)
        for f: Handful in flying.duplicate():
            _back(f)
        fire.process_mode = Node.PROCESS_MODE_DISABLED
        boil.stop()

# ------------------------------------------------------------------ what there is

func _make() -> void:
    made = true
    mortar = _piece("mortar", Transform3D(Basis(Vector3.UP, .4), _v(place.mortar)), .10, .20)
    pestle = _piece("pestle", Transform3D.IDENTITY, .14)
    pan = _piece("pan", Transform3D(Basis(Vector3.UP, .20), _v(place.pan) + Vector3.UP * .008), .30, .20)
    for i in HERBS.size():
        var k := HERBS[i]
        paints[k] = _paint(.05)
        var node := _model("heap_" + k, paints[k])
        node.position = _v(place.bowls[i]) + Vector3.UP * .032
        node.rotation.y = i * 1.7
        add_child(node)
        heaps[k] = node
    flask_paint = things.paint.duplicate()
    flask_paint.set_shader_parameter("shine", 1.)
    for at: Array in place.flasks:
        var node: Node3D = things.model(&"flask", flask_paint)
        node.position = _v(at) + Vector3.UP * .031
        node.rotation.y = flasks.size() * 1.3
        add_child(node)
        flasks.append(node)
    mash = _model("mash", _paint(.10)).get_child(0)
    powder = _model("powder", _paint(.12)).get_child(0)
    for m: MeshInstance3D in [mash, powder]:
        m.owner = null
        m.get_parent().remove_child(m)
        mortar.node.add_child(m)
    fire = Fire.new()
    fire.wide = Vector2(.088, .088)
    fire.tall = .07
    fire.tongues = 5
    fire.sparks = 3
    fire.heat = .8
    fire.speaks = false
    fire.position = _v(place.fire) + Vector3.UP * .026
    add_child(fire)
    fire.get_child(0).scale = Vector3(1., .42, 1.)
    _make_water()
    crumbs = _drops(.007, 90, .42)
    stream = _drops(.011, 110, .36)
    (stream.mesh as SphereMesh).height = .030
    _make_steam()
    _make_book()
    boil.stream = load("res://brew/sound/boil.ogg")
    boil.stream.loop = true
    boil.unit_size = 1.2
    boil.volume_db = -60.
    boil.position = _v(place.fire) + Vector3.UP * .1
    add_child(boil)
    for i in 4:
        var v := AudioStreamPlayer3D.new()
        v.unit_size = 1.6
        add_child(v)
        voices.append(v)

static func _v(p: Array) -> Vector3:
    return Vector3(p[0], p[1], p[2])

func _paint(shine: float) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.shader = Paint
    m.set_shader_parameter("albedo", load("res://brew/brew_albedo.jpg"))
    m.set_shader_parameter("shine", shine)
    return m

func _model(what: String, look: Material) -> Node3D:
    var node: Node3D = load("res://brew/%s.glb" % what).instantiate()
    for mesh: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
        mesh.material_override = look
        mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    return node

func _piece(what: String, home: Transform3D, shine: float, dark := 0.) -> Piece:
    var p := Piece.new()
    p.paint = _paint(shine)
    p.node = _model(what, p.paint)
    p.home = home
    p.node.transform = home
    add_child(p.node)
    if dark:
        p.shadow = MeshInstance3D.new()
        var quad := QuadMesh.new()
        quad.size = Vector2.ONE * dark * 1.5
        quad.orientation = PlaneMesh.FACE_Y
        p.shadow.mesh = quad
        var m := ShaderMaterial.new()
        m.shader = preload("under.gdshader")
        p.shadow.material_override = m
        p.shadow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        add_child(p.shadow)
    return p

func _make_water() -> void:
    water = MeshInstance3D.new()
    var disc := PlaneMesh.new()
    disc.size = Vector2.ONE * 2.
    water.mesh = disc
    water_paint = ShaderMaterial.new()
    water_paint.shader = preload("water.gdshader")
    water.material_override = water_paint
    water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(water)

func _drops(size: float, many: int, life: float) -> CPUParticles3D:
    var p := CPUParticles3D.new()
    var lump := SphereMesh.new()
    lump.radius = size / 2.
    lump.height = size
    lump.radial_segments = 5
    lump.rings = 2
    p.mesh = lump
    p.amount = many
    p.lifetime = life
    p.local_coords = false
    p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
    p.emission_sphere_radius = .012
    p.direction = Vector3.DOWN
    p.spread = 12.
    p.initial_velocity_min = .1
    p.initial_velocity_max = .3
    p.scale_amount_min = .5
    p.scale_amount_max = 1.
    p.emitting = false
    p.material_override = _paint(.2)
    var white := Image.create(1, 1, false, Image.FORMAT_RGB8)
    white.fill(Color.WHITE)
    (p.material_override as ShaderMaterial).set_shader_parameter("albedo", ImageTexture.create_from_image(white))
    p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(p)
    return p

func _make_steam() -> void:
    steam = CPUParticles3D.new()
    var quad := QuadMesh.new()
    quad.size = Vector2.ONE * .12
    steam.mesh = quad
    var m := ShaderMaterial.new()
    m.shader = preload("steam.gdshader")
    m.set_shader_parameter("puff", preload("res://art/puff.png"))
    steam.material_override = m
    steam.amount = 9
    steam.lifetime = 2.2
    steam.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
    steam.emission_sphere_radius = .035
    steam.gravity = Vector3(0, .05, 0)
    steam.direction = Vector3.UP
    steam.spread = 14.
    steam.initial_velocity_min = .09
    steam.initial_velocity_max = .16
    steam.scale_amount_min = .6
    steam.scale_amount_max = 1.2
    var grow := Curve.new()
    grow.add_point(Vector2(0, .35))
    grow.add_point(Vector2(1, 1.))
    steam.scale_amount_curve = grow
    var fade := Gradient.new()
    fade.offsets = PackedFloat32Array([0., .25, 1.])
    fade.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 0)])
    steam.color_ramp = fade
    steam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(steam)

# ------------------------------------------------------------------ every frame

func _process(delta: float) -> void:
    if not here or doors.busy:
        return
    delta = clampf(delta, .001, .05)
    var bench: Vector3 = to_global(_v(place.mortar))
    if laid == 0. and Vector2(bench.x - head.global_position.x, bench.z - head.global_position.z).length() < 1.5:
        laid = .01
    _lay_out(delta)
    for i in 2:
        _reach(i)
        # Nothing leaves the bench.
        if carry.holds[i] == &"brew" and carry.at(i).distance_to(bench) > 2.:
            _let_go(i)
    for p: Piece in [mortar, pan]:
        _move(p, delta)
    _grind(delta)
    for f: Handful in flying.duplicate():
        _fly(f, delta)
    _tip(delta)
    _cook(delta)
    _dip()
    _look()
    _write_down()

# One bowl after the other fills with what is in the bag.
func _lay_out(delta: float) -> void:
    if laid > 0. and laid < 9.:
        laid += delta
    for i in HERBS.size():
        var k := HERBS[i]
        var n: int = things.bag.get(k, 0)
        var to := 0. if n == 0 or laid < .15 + i * .22 else minf(.50 + .17 * n, 1.25)
        if shown[k] == 0. and to > 0.:
            _sound("rustle_%d" % (randi() % 3), heaps[k].position, .5)
        shown[k] = move_toward(shown[k], to, delta * 3.)
        heaps[k].visible = shown[k] > .02
        heaps[k].scale = Vector3(minf(.72 + .28 * shown[k], 1.), maxf(shown[k], .02), minf(.72 + .28 * shown[k], 1.))
    var left := mini(things.bag.get(&"flask", 0), flasks.size()) if laid > 0. else 0
    for i in flasks.size():
        flasks[i].visible = i < left

## What a free hand could take, and taking it.
func _reach(i: int) -> void:
    if not carry.seen[i] or carry.holds[i] != &"" or things.still:
        near[i] = ""
        return
    var p: Vector3 = to_local(carry.at(i))
    var best := ""
    var least := REACH
    var tries := {}
    if pestle.hand < 0:
        var t := pestle.node.transform
        tries["pestle"] = p.distance_to(Geometry3D.get_closest_point_to_segment(p, t * Vector3(0, -.03, 0), t * Vector3(0, .07, 0)))
    if mortar.hand < 0:
        var q := mortar.node.transform.affine_inverse() * p
        var side := Vector3(q.x, 0, q.z).normalized() * .078
        tries["mortar"] = q.distance_to(side + Vector3.UP * clampf(q.y, .04, .10)) + .015
    if pan.hand < 0:
        var t := pan.node.transform
        tries["pan"] = p.distance_to(Geometry3D.get_closest_point_to_segment(p, t * Vector3(.13, BRIM, 0), t * Vector3(.27, BRIM, 0)))
    for k: StringName in HERBS:
        if things.bag.get(k, 0) > 0 and shown[k] > 0.:
            tries[String(k)] = p.distance_to(heaps[k].position + Vector3.UP * .035) - .015
    for k in flasks.size():
        if flasks[k].visible:
            tries["flask"] = minf(tries.get("flask", 1.), p.distance_to(flasks[k].position + Vector3.UP * .02))
    for what: String in tries:
        if tries[what] < least:
            least = tries[what]
            best = what
    if best and best != near[i]:
        carry.buzz(i, .12, .02)
    near[i] = best
    if not best or not carry.just[i]:
        return
    carry.buzz(i, .3, .04)
    match best:
        "pestle", "mortar", "pan":
            var piece: Piece = {"pestle": pestle, "mortar": mortar, "pan": pan}[best]
            piece.hand = i
            carry.holds[i] = &"brew"
            combat.noise.play("grab", carry.at(i), .5)
            piece.off = _hand(i).affine_inverse() * piece.node.global_transform
            if best == "pan":
                on_fire = false
                piece.off = _on_handle(i, piece)
        "flask":
            things.take(&"flask", i)
        _:
            _take(StringName(best), i)
    near[i] = ""

func _let_go(i: int) -> void:
    for f: Handful in flying.duplicate():
        if f.hand == i:
            _back(f)
    for p: Piece in [mortar, pestle, pan]:
        if p.hand == i:
            p.hand = -1
    in_hollow = in_hollow and pestle.hand >= 0
    carry.holds[i] = &""

func _hand(i: int) -> Transform3D:
    return carry.controllers[i].global_transform.orthonormalized()

# ------------------------------------------------------------------ handfuls

func _take(kind: StringName, i: int) -> void:
    things.bag[kind] -= 1
    things.changed.emit()
    carry.holds[i] = &"brew"
    var f := Handful.new()
    f.kind = kind
    f.hand = i
    f.paint = _paint(.05)
    f.node = _model("handful_" + kind, f.paint)
    add_child(f.node)
    flying.append(f)
    _sound("rustle_%d" % (randi() % 3), to_local(carry.at(i)), .8)

func _fly(f: Handful, delta: float) -> void:
    if f.hand >= 0:
        var i := f.hand
        var grip: Dictionary = combat.GRIPS["left" if i == 0 else "right"].ball
        hands.grasp[i] = grip.bends
        var was := f.node.global_position
        f.node.global_transform = hands.hands[i].global_transform * (grip.lies as Transform3D)
        f.speed = f.speed.lerp((f.node.global_position - was) / delta, 1. - exp(-delta * 25.))
        if carry.closed[i] and carry.seen[i]:
            return
        carry.holds[i] = &""
        f.hand = -1
        f.speed = f.speed.limit_length(1.) * .4
        f.into = _under(f.node.position)
        if not f.into:
            _back(f)
        return
    # It falls to the middle of what it was dropped over.
    f.time += delta
    f.speed.y -= 9.8 * delta
    var to: Vector3 = mortar.node.position + Vector3.UP * .06 if f.into == "mortar" else pan.node.position + Vector3.UP * (FULL if full > .3 else .06)
    f.node.position += Vector3(0, f.speed.y * delta, 0)
    var level := to.lerp(f.node.position, exp(-delta * 12.))
    f.node.position = Vector3(level.x, maxf(f.node.position.y, to.y), level.z)
    f.node.scale = Vector3.ONE * lerpf(1., .8, minf(f.time * 5., 1.))
    if f.node.position.y > to.y and f.time < 1.:
        return
    if f.into == "mortar":
        # What comes on top has to be ground as well.
        ground = ground * in_mortar.size() / (in_mortar.size() + 1.)
        in_mortar.append(f.kind)
        _sound("rustle_%d" % (randi() % 3), to, .7)
    else:
        _add([[f.kind, false]])
        _sound("plop_%d" % (randi() % 3), to, .7)
    flying.erase(f)
    f.node.queue_free()

## What it would fall into from there.
func _under(p: Vector3) -> String:
    for what: String in ["mortar", "pan"]:
        var piece := mortar if what == "mortar" else pan
        var to := p - piece.node.position
        if Vector2(to.x, to.z).length() < .105 and to.y > .04 and to.y < .55 and piece.node.basis.y.y > .8:
            if (in_mortar.size() if what == "mortar" else in_pan.size()) < MOST:
                return what
    return ""

func _back(f: Handful) -> void:
    things.bag[f.kind] = things.bag.get(f.kind, 0) + 1
    things.changed.emit()
    if f.hand >= 0:
        carry.holds[f.hand] = &""
    flying.erase(f)
    f.node.queue_free()
    if here:
        _sound("rustle_%d" % (randi() % 3), heaps[f.kind].position, .5)

# ------------------------------------------------------------------ mortar, pestle and pan

func _move(p: Piece, delta: float) -> void:
    if p.hand >= 0:
        var i := p.hand
        if carry.closed[i] and carry.seen[i]:
            var to := global_transform.affine_inverse() * (_hand(i) * p.off)
            # It cannot go down through the bench.
            to.origin.y = maxf(to.origin.y, place.mortar[1] + (0. if to.basis.y.y > .7 else .06))
            p.node.transform = to
            if p == pan:
                _keep_handle(i)
            else:
                hands.grasp[i] = combat.GRIPS["left" if i == 0 else "right"].loaf.bends
            return
        p.hand = -1
        carry.holds[i] = &""
        carry.buzz(i, .2, .03)
        if p == pan:
            var at := p.node.position
            on_fire = at.distance_to(_v(place.fire)) < at.distance_to(_v(place.pan))
        _sound("", p.node.position, .5)
    var home := p.home
    if p == pan and on_fire:
        home = Transform3D(Basis(Vector3.UP, .16), _v(place.fire) + Vector3.UP * .046)
    var was := p.node.position.distance_to(home.origin)
    # First over the place, then down on it.
    var over := Vector2(p.node.position.x - home.origin.x, p.node.position.z - home.origin.z).length()
    var goal := home.origin + Vector3.UP * clampf(over * .8, 0., .12)
    p.node.position = p.node.position.lerp(goal, 1. - exp(-delta * 13.))
    p.node.basis = Basis(p.node.basis.get_rotation_quaternion().slerp(home.basis.get_rotation_quaternion(), 1. - exp(-delta * 11.)))
    var now := p.node.position.distance_to(home.origin)
    if was > .004 and now <= .004:
        combat.noise.play("knock", to_global(home.origin), .35, .8 if p == mortar else 1.25)

# The hand goes round the handle where it is nearest, with the thumb's side the way it already points.
func _on_handle(i: int, p: Piece) -> Transform3D:
    var grip: Dictionary = combat.GRIPS["left" if i == 0 else "right"].bow
    var now: Transform3D = hands.hands[i].global_transform * (grip.lies as Transform3D)
    var t := p.node.global_transform
    var along := t.basis.x.normalized()
    var y := along if along.dot(now.basis.y) > 0. else -along
    var x := now.basis.x - y * now.basis.x.dot(y)
    x = x.normalized() if x.length() > .1 else t.basis.z.cross(y).normalized()
    var at := t.affine_inverse() * now.origin
    var spot := t * Vector3(clampf(at.x, .165, .235), GRIP.y, 0.)
    p.home.basis = p.home.basis.orthonormalized()
    held_at = t.affine_inverse() * Transform3D(Basis(x, y, x.cross(y)), spot)
    return _hand(i).affine_inverse() * t

var held_at: Transform3D # the hand's place on the pan

func _keep_handle(i: int) -> void:
    combat.hold(i, "bow", pan.node.global_transform * held_at)

func _grind(delta: float) -> void:
    var m := mortar.node.transform
    var top := .061 + .004 * in_mortar.size() # how low the middle of the head can go
    if pestle.hand >= 0:
        var i := pestle.hand
        if not carry.closed[i] or not carry.seen[i]:
            pestle.hand = -1
            carry.holds[i] = &""
            in_hollow = false
            return
        var grip: Dictionary = combat.GRIPS["left" if i == 0 else "right"].bunch
        hands.grasp[i] = grip.bends
        var t: Transform3D = global_transform.affine_inverse() * (hands.hands[i].global_transform * (grip.lies as Transform3D))
        # Either end down: the head is always the end that points at the bench.
        if t.basis.y.y < 0.:
            t.basis = t.basis * Basis(Vector3.BACK, PI)
        var tip := m.affine_inverse() * (t * Vector3(0, -DOWN, 0))
        var out := Vector2(tip.x, tip.z).length()
        in_hollow = out < (.115 if in_hollow else .072) and tip.y < RIM + .035 and tip.y > -.20 and m.basis.y.y > .7
        if in_hollow:
            var free := tip
            tip.y = maxf(tip.y, top)
            tip = _inside(tip)
            tip.y = maxf(tip.y, top)
            var c := m * tip
            var y := (t.origin - c).normalized()
            var x := (t.basis.x - y * t.basis.x.dot(y)).normalized()
            t = Transform3D(Basis(x, y, x.cross(y)), c + y * DOWN)
            combat.hold(i, "bunch", global_transform * t)
            var pressing := free.distance_to(tip) > .002 or tip.y < top + .010
            var way := tip.distance_to(last)
            fast = lerpf(fast, way / delta, 1. - exp(-delta * 14.))
            if pressing and in_mortar.size() > 0 and tip.y < top + .03:
                _rub(minf(way, .05), i)
            last = tip
        else:
            last = tip
        pestle.node.transform = t
        return
    # It leans in the mortar when nobody has it.
    var rest := _inside(Vector3(-.018, top, .012))
    var y := Vector3(.42, 1., -.30).normalized()
    var x := (Vector3.RIGHT - y * y.x).normalized()
    var goal := m * Transform3D(Basis(x, y, x.cross(y)), rest + y * DOWN)
    var k := 1. - exp(-delta * 14.) if mortar.hand < 0 else 1.
    pestle.node.position = pestle.node.position.lerp(goal.origin, k)
    pestle.node.basis = Basis(pestle.node.basis.get_rotation_quaternion().slerp(goal.basis.get_rotation_quaternion(), k))

## The middle of the pestle's head, kept in the hollow.
func _inside(p: Vector3) -> Vector3:
    var room := HOLLOW - HEAD
    if p.y < BALL.y:
        return BALL + (p - BALL).limit_length(room)
    var out := Vector2(p.x, p.z).limit_length(room)
    return Vector3(out.x, p.y, out.y)

func _rub(way: float, i: int) -> void:
    if ground < 1.:
        ground = minf(ground + way / (.45 + .32 * in_mortar.size()), 1.)
        if ground == 1.:
            carry.buzz(i, .5, .08)
    rubbed += way
    if rubbed > .06:
        rubbed = 0.
        _sound("grind_%d" % (randi() % 5), mortar.node.position, clampf(fast * 1.6, .15, .9), lerpf(.85, 1.1, ground))
        carry.buzz(i, clampf(fast * .5, .08, .35), .03)

# ------------------------------------------------------------------ pouring

## The lowest place of a rim, where it runs over.
func _lip(t: Transform3D, high: float, wide: float) -> Vector3:
    var down := Vector3.DOWN - t.basis.y * Vector3.DOWN.dot(t.basis.y)
    return t * Vector3(0, high, 0) + (down.normalized() * wide if down.length() > .01 else Vector3.ZERO)

func _over_pan(p: Vector3) -> bool:
    var to := p - pan.node.position
    return Vector2(to.x, to.z).length() < .13 and to.y > .06 and to.y < .6 and pan.node.basis.y.y > .8

func _tip(delta: float) -> void:
    var t := mortar.node.transform
    var pouring := mortar.hand >= 0 and t.basis.y.y < .42 and in_mortar.size() > 0
    crumbs.emitting = pouring
    if pouring:
        var lip := _lip(t, RIM, .062)
        crumbs.position = lip
        if spilt == 0.:
            _sound("sift", lip, .8)
        spilt += delta / .7
        if _over_pan(lip):
            caught += delta / .7
        if spilt >= 1.:
            if caught > .4:
                _add(in_mortar.map(func(k: StringName) -> Array: return [k, ground > .7]))
                _sound("plop_%d" % (randi() % 3), pan.node.position + Vector3.UP * .1, .7)
            in_mortar.clear()
            ground = 0.
            spilt = 0.
            caught = 0.
    elif in_mortar.is_empty() or mortar.hand < 0:
        spilt = 0.
        caught = 0.
    # The pan runs over sooner, the fuller it is.
    t = pan.node.transform
    var runs := pan.hand >= 0 and full > 0. and t.basis.y.y < lerpf(.35, .80, full)
    if runs and not stream.emitting:
        _sound("pour", t.origin, .8)
    stream.emitting = runs
    if runs:
        var lip := _lip(t, BRIM, .070)
        stream.position = lip
        var flask := _flask_at(lip)
        if flask and brewed:
            _fill(flask)
        full = maxf(full - delta / 1.1, 0.)
        if full == 0.:
            _empty()
    # Standing empty, it gets fresh water from the bucket.
    if pan.hand < 0 and full < 1. and not brewed and pan.node.position.y < place.mortar[1] + .08:
        if not filling:
            filling = true
            _sound("pour", pan.node.position, .6)
        full = minf(full + delta / 1., 1.)
        warm = minf(warm, .5)
    else:
        filling = false

func _empty() -> void:
    in_pan.clear()
    cooked = 0.
    brewed = false

func _add(what: Array) -> void:
    if brewed:
        # That was good as it was.
        brewed = false
        cooked = 0.
    in_pan.append_array(what)

## "short" while something is missing, "right" when it is all in, and "wrong" when it cannot come right any more.
func _state() -> String:
    var n := {}
    for h: Array in in_pan:
        if not NEEDS.has(h[0]) or NEEDS[h[0]][1] and not h[1]:
            return "wrong"
        n[h[0]] = n.get(h[0], 0) + 1
    var short := false
    for k: StringName in NEEDS:
        if n.get(k, 0) > NEEDS[k][0]:
            return "wrong"
        short = short or n.get(k, 0) < NEEDS[k][0]
    return "short" if short else "right"

func _cook(delta: float) -> void:
    if on_fire and pan.hand < 0 and full > 0.:
        warm = minf(warm + delta / BOILS, 1.)
    else:
        warm = maxf(warm - delta / 30., 0.)
    var state := _state()
    if warm > .85 and in_pan.size() > 0 and state != "short":
        cooked = minf(cooked + delta / (COOKS if state == "right" else 5.), 1.)
        if cooked == 1. and state == "right" and not brewed:
            brewed = true
            _sound("plop_0", pan.node.position, .9)
    boil.position = pan.node.position + Vector3.UP * .1
    boil.volume_db = linear_to_db(maxf(smoothstep(.45, 1., warm) * minf(full * 3., 1.) * .8, .0001))
    boil.pitch_scale = lerpf(.8, 1.05, warm)

func _dip() -> void:
    if not brewed:
        return
    for t: Object in things.out:
        if t.kind == &"flask" and t.hand >= 0:
            var p: Vector3 = pan.node.transform.affine_inverse() * to_local(t.node.global_position)
            if Vector2(p.x, p.z).length() < MOUTH + .02 and p.y < BRIM + .035 and p.y > 0.:
                _fill(t)
                return

func _flask_at(lip: Vector3) -> Object:
    for t: Object in things.out:
        if t.kind == &"flask":
            var mouth: Vector3 = to_local(t.node.to_global(Vector3(0, .085, 0)))
            if Vector2(mouth.x - lip.x, mouth.z - lip.z).length() < .06 and mouth.y < lip.y + .03 and mouth.y > lip.y - .4:
                return t
    return null

func _fill(t: Object) -> void:
    things.turn_into(t, MAKES)
    filled.emit()
    _sound("glug", to_local(t.node.global_position), .9)
    if t.hand >= 0:
        carry.buzz(t.hand, .4, .10)
    full -= 1. / FILLS
    if full < .1:
        full = 0.
        _empty()

# ------------------------------------------------------------------ how it looks

func _mix(kinds: Array) -> Vector3:
    var c := Vector3.ZERO
    for k: StringName in kinds:
        c += TINTS[k]
    return c / maxf(kinds.size(), 1.)

func _look() -> void:
    var room: Node3D = doors.room
    for p: Piece in [mortar, pestle, pan]:
        p.paint.set_shader_parameter("shade", room.light_at(p.node.global_position + Vector3.UP * .08))
        if p.shadow:
            var up: float = p.node.position.y - place.mortar[1]
            p.shadow.visible = up < .10 and p.node.basis.y.y > .8 and not (p == pan and on_fire)
            p.shadow.position = Vector3(p.node.position.x, place.mortar[1] + .004, p.node.position.z)
            (p.shadow.material_override as ShaderMaterial).set_shader_parameter("much", .62 * (1. - up / .10))
    var light: Vector3 = room.light_at(to_global(_v(place.mortar) + Vector3.UP * .08))
    for k: StringName in HERBS:
        paints[k].set_shader_parameter("shade", light)
    flask_paint.set_shader_parameter("shade", light)
    for f in flying:
        f.paint.set_shader_parameter("shade", room.light_at(f.node.global_position))
    # In the mortar: whole at first, then a paste.
    var n := in_mortar.size()
    var tint := _mix(in_mortar)
    var high := .010 + .005 * n
    var wide := sqrt(maxf(HOLLOW * HOLLOW - pow(BALL.y - FLOOR - high, 2.), .0001)) / .048 * .98
    mash.visible = n > 0 and ground < .75
    powder.visible = n > 0 and ground > .3
    mash.position.y = FLOOR + high - .004
    powder.position.y = FLOOR + high - .004
    mash.scale = Vector3(wide, lerpf(1.25, .30, minf(ground / .75, 1.)) * (.7 + .2 * n), wide)
    powder.scale = Vector3(wide, lerpf(.5, 1.1, ground), wide)
    for m: MeshInstance3D in [mash, powder]:
        m.rotation.y = ground * 9.
        (m.material_override as ShaderMaterial).set_shader_parameter("shade", light)
        (m.material_override as ShaderMaterial).set_shader_parameter("tint", tint * (1.15 if m == mash else lerpf(1.10, .90, ground)))
    crumbs.material_override.set_shader_parameter("tint", tint * 1.3)
    crumbs.material_override.set_shader_parameter("shade", light)
    # In the pan.
    var state := _state()
    var kinds := in_pan.map(func(h: Array) -> StringName: return h[0])
    var c := WATER
    if in_pan.size() > 0:
        c = WATER.lerp(_mix(kinds) * .8, minf(.45 + .16 * in_pan.size(), .9) * lerpf(.7, 1., warm))
        c = c.lerp(DONE if state != "wrong" else SPOILT, cooked)
    now_colour = now_colour.lerp(c, .06)
    water.visible = full > .02 and pan.node.basis.y.y > .45
    var level := lerpf(.052, FULL, full)
    var tilt := pan.node.transform
    # The surface stays level as long as the pan has room for it.
    var flat := Basis(Quaternion(tilt.basis.y, Vector3.UP).slerp(Quaternion.IDENTITY, .35)) * tilt.basis
    water.transform = Transform3D(flat.scaled_local(Vector3.ONE * lerpf(.050, .0775, smoothstep(0., .6, full))), tilt * Vector3(0, level, 0))
    water_paint.set_shader_parameter("colour", now_colour)
    water_paint.set_shader_parameter("boils", smoothstep(.55, 1., warm))
    water_paint.set_shader_parameter("bits", minf(in_pan.size() * .22, .8) * (1. - .7 * cooked))
    water_paint.set_shader_parameter("shade", room.light_at(pan.node.global_position + Vector3.UP * .1))
    stream.material_override.set_shader_parameter("tint", now_colour * 1.6)
    stream.material_override.set_shader_parameter("shade", light)
    steam.position = tilt * Vector3(0, BRIM, 0)
    steam.emitting = warm > .4 and full > .05
    steam.material_override.set_shader_parameter("much", smoothstep(.4, 1., warm))
    for m in leaves:
        m.set_shader_parameter("shade", light)

var now_colour := WATER

func _sound(what: String, at: Vector3, loud := 1., pitch := 1.) -> void:
    if not what:
        return
    var best := voices[0]
    for v in voices:
        if not v.playing:
            best = v
            break
        if v.get_playback_position() > best.get_playback_position():
            best = v
    best.stream = load("res://brew/sound/%s.wav" % what)
    best.position = at
    best.volume_db = linear_to_db(loud)
    best.pitch_scale = pitch * randf_range(.95, 1.06)
    best.play()

# ------------------------------------------------------------------ the book

const DOTS := Vector2(600, 790) # a page of it

# Two leaves with the bend that tools/herb_shop.py gave them, just above its own.
func _make_book() -> void:
    pages.size = Vector2i(int(DOTS.x) * 2, int(DOTS.y))
    pages.disable_3d = true
    pages.transparent_bg = true
    pages.render_target_update_mode = SubViewport.UPDATE_DISABLED
    add_child(pages)
    ink.size = pages.size
    ink.draw.connect(_write)
    pages.add_child(ink)
    var b: Dictionary = place.book
    var t := deg_to_rad(b.tilt)
    var across := Vector3(0, 0, -1)
    var out := Vector3(sin(t), cos(t), 0)
    var down := Vector3(cos(t), -sin(t), 0)
    for s: int in [-1, 1]:
        var st := SurfaceTool.new()
        st.begin(Mesh.PRIMITIVE_TRIANGLES)
        var n := 18
        for i in n:
            for q: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
                var u := float(i + q.x) / n
                var high := .0078 + .026 * sin(PI * minf(1., u * 1.3) * .75) * (1. - .35 * u)
                var p: Vector3 = across * s * (.0032 + b.wide * u * .997) + out * high + down * (q.y - .5) * b.high * .996
                st.set_uv(Vector2(.5 + s * u * .5, q.y))
                st.set_normal((out - across * s * (.075 * cos(PI * minf(1., u * 1.3) * .75) * 2. - .02)).normalized())
                st.add_vertex(_v(b.middle) + p)
        var leaf := MeshInstance3D.new()
        leaf.mesh = st.commit()
        var m := ShaderMaterial.new()
        m.shader = preload("page.gdshader")
        m.set_shader_parameter("page", pages.get_texture())
        m.set_shader_parameter("skin", load("res://book/yours.webp"))
        leaf.material_override = m
        leaf.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        add_child(leaf)
        leaves.append(m)

## Which lines have been done, and whether something is amiss.
func _steps() -> Array[bool]:
    var ready_ := in_pan.count([&"poppies", true]) if in_pan else 0
    var whole := in_mortar.count(&"poppies")
    var state := _state()
    return [ready_ >= 2 or whole >= 2 and ground > .7 or brewed, state == "right" or brewed, brewed, false]

func _foot() -> String:
    if _state() == "wrong":
        return "That is not it. Tip it out and start again."
    if brewed:
        return ""
    for k: StringName in NEEDS:
        var have: int = things.bag.get(k, 0) + in_mortar.count(k) + in_pan.filter(func(h: Array) -> bool: return h[0] == k).size()
        for f in flying:
            have += int(f.kind == k)
        if have < NEEDS[k][0]:
            return "Both flowers grow wild about the house."
    return ""

func _write_down() -> void:
    var now := str(_steps()) + _foot()
    if now != written:
        written = now
        ink.queue_redraw()
        pages.render_target_update_mode = SubViewport.UPDATE_ONCE

func _write() -> void:
    # The left page: what it is.
    var mid := DOTS.x * .47
    Pen.write(ink, Vector2(mid, 120), "Poppy", "title", 104, Pen.RED, .5)
    Pen.write(ink, Vector2(mid, 214), "draught", "title", 104, Pen.RED, .5)
    Pen.drawing(ink, "draught", Vector2(mid, 420), 330.)
    Pen.write(ink, Vector2(mid, 660), "For pain, and for sleep.", "ital", 50, Pen.INK, .5)
    Pen.write(ink, Vector2(mid, 722), "Fills two flasks.", "ital", 50, Pen.INK, .5)
    # The right one: how it is made.
    var left := DOTS.x + 62.
    var y := 92.
    var done := _steps()
    var lines := [["Grind two handfuls", "of poppies."], ["Tip them in the pan,", "with one handful", "of chamomile."], ["Boil it on the coals", "till it turns dark red."], ["Dip a flask in it."]]
    for i in lines.size():
        var c := Color(Pen.INK, .45) if done[i] else Pen.INK
        Pen.write(ink, Vector2(left, y), str(i + 1), "title", 60, Color(Pen.RED, c.a))
        for line: String in lines[i]:
            Pen.write(ink, Vector2(left + 52., y), line, "text", 52, c)
            y += 56.
        if done[i]:
            var at := Vector2(left + 466., y - 72.)
            ink.draw_polyline(PackedVector2Array([at, at + Vector2(16, 22), at + Vector2(52, -40)]), Pen.RED, 8., true)
        y += 24.
    var foot := _foot()
    if foot:
        var words := foot.split(" ")
        var line := ""
        y = DOTS.y - 92.
        for w in words:
            if line and Pen.wide(line + " " + w, "ital", 46) > 470.:
                Pen.write(ink, Vector2(left, y), line, "ital", 46, Pen.RED)
                y += 50.
                line = w
            else:
                line = w if line.is_empty() else line + " " + w
        Pen.write(ink, Vector2(left, y), line, "ital", 46, Pen.RED)
