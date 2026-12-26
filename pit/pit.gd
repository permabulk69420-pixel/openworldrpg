extends Node3D
## The circle in the cellar, those who stand round it, and the man in it. Step in with nothing in your hands and put up both
## fists: that is all it takes. Leave the circle, and it is over. In the circle a hand takes hold of nothing: no sword comes out.

const Boxer := preload("boxer.gd")
const Fists := preload("fists.gd")
const Fire := preload("res://world/fire.gd")
const GAP := 119. # degrees: the way in from the door
const GAP_WIDE := 15.
const SOUNDS := {"face": 4, "ribs": 3, "arm": 3, "past": 3}
const RESTS := 9. # seconds before he will have another go
const FLOOR := Vector3(-1.7, .18, 3.3) # where you wake up when you have been put on yours

var doors: Node3D
var room: Node3D
var head: Node3D
var hands: Node3D
var player: CharacterBody3D
var carry: Node3D
var combat: Node3D
var life: Node3D
var middle := Vector3.ZERO
var wide := 2.4
var boxer: Boxer
var fists := Fists.new()
var paint := ShaderMaterial.new()
var clock := 0.
var wild := .3
var bump := 0.
var raised := 0.
var outside := 0.
var rest := 2.
var fought := false
var walla: Array[AudioStreamPlayer3D] = []
var one := AudioStreamPlayer3D.new()
var voices: Array[AudioStreamPlayer3D] = []
var sounds := {}
var next_light := 0.
signal over(won: bool)

func _ready() -> void:
    process_priority = 9
    var p: Array = room.places.pit
    middle = room.to_global(Vector3(p[0], p[1], p[2]))
    wide = p[3]
    fists.pit = self
    fists.head = head
    fists.hands = hands
    fists.carry = carry
    fists.player = player
    add_child(fists)
    _crowd()
    _blood()
    _noise()
    boxer = Boxer.new()
    boxer.pit = self
    room.add_child(boxer)
    boxer.position = Vector3(p[0] + .25, .18, p[2] - 1.35)
    boxer.setup("brawler", room, head)
    boxer.post = boxer.global_position
    boxer.set_meta("floor", .02)
    room.seats.append(boxer)
    room._light(boxer)
    Fire.gusts = 1.
    get_tree().call_group(&"music", &"hush", true)

func _exit_tree() -> void:
    Fire.gusts = 0.
    carry.fists = false
    life.daze = 0.
    if get_tree():
        get_tree().call_group(&"music", &"hush", false)

# ------------------------------------------------------------------ those who watch

func _crowd() -> void:
    paint.shader = preload("crowd.gdshader")
    paint.set_shader_parameter("lamp", middle + Vector3.UP * 2.3)
    var luck := RandomNumberGenerator.new()
    luck.seed = 5
    var spots: Array[Vector2] = []
    for row in 2:
        var many := 19 if row == 0 else 15
        for i in many:
            var a := 360. * (i + .5 * row) / many + luck.randf_range(-3., 3.)
            var r := (2.98 + luck.randf_range(-.06, .14)) if row == 0 else (3.75 + luck.randf_range(-.12, .25))
            var at := Vector2(cos(deg_to_rad(a)), sin(deg_to_rad(a))) * r
            if absf(wrapf(a - GAP, -180., 180.)) < GAP_WIDE + (0. if row == 0 else 3.):
                continue
            # Not in a pier, and not on the stool.
            if absf(absf(at.x) - 2.98) < .62 and absf(absf(at.y) - 2.98) < .62 or at.distance_to(Vector2(2.5, -2.2)) < .62:
                continue
            spots.append(at)
    var kinds: Array = [[], [], [], [], [], []]
    for i in spots.size():
        kinds[(i * 5 + i / 6) % 6].append(spots[i])
    for k in 6:
        if not kinds[k] or not ResourceLoader.exists("res://people/crowd/%d.res" % k):
            continue
        var many := MultiMesh.new()
        many.transform_format = MultiMesh.TRANSFORM_3D
        many.use_colors = true # without it the colours of the corners come out wrong
        many.use_custom_data = true
        many.mesh = load("res://people/crowd/%d.res" % k)
        many.instance_count = kinds[k].size()
        var b := PackedFloat32Array()
        for at: Vector2 in kinds[k]:
            var big := luck.randf_range(.94, 1.05)
            var turn := Basis(Vector3.UP, atan2(-at.x, -at.y) + luck.randf_range(-.22, .22)) * Basis.from_scale(Vector3(big * luck.randf_range(.95, 1.08), big, big))
            b.append_array([turn.x.x, turn.y.x, turn.z.x, at.x, turn.x.y, turn.y.y, turn.z.y, 0., turn.x.z, turn.y.z, turn.z.z, at.y])
            b.append_array([1., 1., 1., 1., luck.randf(), luck.randf_range(3.6, 6.4), luck.randf(), at.length()])
        many.buffer = b
        var node := MultiMeshInstance3D.new()
        node.multimesh = many
        node.material_override = paint
        node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        node.custom_aabb = AABB(Vector3(-4.6, 0, -4.6), Vector3(9.2, 2.6, 9.2))
        node.name = "Watch%d" % k
        room.add_child(node)
        node.position = Vector3(room.places.pit[0], .18, room.places.pit[2])
    # They stand close enough together that nobody gets through, except where they have left a way in.
    var wall := StaticBody3D.new()
    room.add_child(wall)
    wall.position = Vector3(room.places.pit[0], 1.1, room.places.pit[2])
    var parts := 30
    for i in parts:
        var a := 360. * (i + .5) / parts
        if absf(wrapf(a - GAP, -180., 180.)) < GAP_WIDE - 1.:
            continue
        var c := CollisionShape3D.new()
        var box := BoxShape3D.new()
        box.size = Vector3(TAU * 3.05 / parts + .04, 1.9, .30)
        c.shape = box
        var way := Vector3(cos(deg_to_rad(a)), 0, sin(deg_to_rad(a)))
        c.transform = Transform3D(Basis(way.cross(Vector3.UP), Vector3.UP, -way), way * 3.05)
        wall.add_child(c)

func _blood() -> void:
    var node := MeshInstance3D.new()
    var quad := PlaneMesh.new()
    quad.size = Vector2.ONE * 5.8
    node.mesh = quad
    var m := ShaderMaterial.new()
    m.shader = preload("blood.gdshader")
    m.set_shader_parameter("spilt", load("res://pit/blood.webp"))
    node.material_override = m
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    room.add_child(node)
    node.position = Vector3(room.places.pit[0], .18 + .046, room.places.pit[2])

func _noise() -> void:
    for kind: String in SOUNDS:
        sounds[kind] = range(SOUNDS[kind]).map(func(i: int): return load("res://pit/sound/%s_%d.wav" % [kind, i]))
    for i in 2:
        var v := AudioStreamPlayer3D.new()
        v.stream = load("res://pit/sound/crowd_%d.ogg" % i)
        v.stream.loop = true
        v.unit_size = 5.
        v.max_distance = 40.
        v.panning_strength = .7
        room.add_child(v)
        v.position = Vector3(2.6 if i else -2.6, 1.7, -2.2 if i else 2.0)
        v.play(randf() * 9.)
        walla.append(v)
    one.unit_size = 5.
    one.max_distance = 40.
    one.max_polyphony = 3
    one.panning_strength = .4
    room.add_child(one)
    one.position = Vector3(0, 2., 0)
    for i in 6:
        var v := AudioStreamPlayer3D.new()
        v.unit_size = 3.
        v.max_distance = 30.
        add_child(v)
        voices.append(v)

func sound(kind: String, where: Vector3, loud := 1.) -> void:
    var best := voices[0]
    for v in voices:
        if not v.playing:
            best = v
            break
        if v.get_playback_position() > best.get_playback_position():
            best = v
    best.stream = sounds[kind].pick_random()
    best.global_position = where
    best.volume_db = linear_to_db(loud) + 2.
    best.pitch_scale = randf_range(.92, 1.07)
    best.play()

## They all do the same thing at once: "roar", "win" or "ooh". Nothing is a small roar.
func cheer(what: String) -> void:
    var small := what == ""
    if small:
        what = "roar"
    one.stream = load("res://pit/sound/%s.ogg" % (what if what == "win" else "%s_%d" % [what, randi() % 2]))
    one.volume_db = -5. if small else (3. if what == "win" else 0.)
    one.play()

func stir(much: float) -> void:
    bump = minf(1., bump + much)

func thud(where: Vector3) -> void:
    combat.noise.play("thump", where + Vector3.UP * .2, 1., .65)

# ------------------------------------------------------------------ the fight

func on() -> bool:
    return boxer.fighting()

func _process(delta: float) -> void:
    clock += delta * lerpf(.75, 1.5, wild)
    bump = maxf(0., bump - delta * .45)
    wild = lerpf(wild, clampf((.62 if on() else .22) + bump * .6, 0., 1.), 1. - exp(-delta * 3.))
    paint.set_shader_parameter("wild", wild)
    paint.set_shader_parameter("clock", clock)
    for v in walla:
        v.volume_db = lerpf(-13., 1., wild)
    next_light -= delta
    if next_light < 0.:
        next_light = .2
        room._light(boxer)
    life.daze = fists.daze
    if life.down or doors.busy:
        return
    var here := Vector2(head.global_position.x - middle.x, head.global_position.z - middle.z).length()
    carry.fists = here < wide + .25 and combat.state != combat.HELD and carry.holds[0] == &"" and carry.holds[1] == &""
    if boxer.waiting():
        rest -= delta
        raised = raised + delta if rest < 0. and here < wide and fists.up() else 0.
        if raised > .45:
            _begin()
    elif on():
        outside = outside + delta if here > wide + .35 else 0.
        if outside > 1.2:
            # Walked out on it.
            cheer("ooh")
            boxer.leave()
            _ends(false)

func _begin() -> void:
    raised = 0.
    outside = 0.
    fists.daze = 0.
    fists.breath = maxf(fists.breath, .8)
    boxer.begin()
    cheer("roar")
    stir(.5)

func _ends(won_: bool) -> void:
    rest = RESTS
    fought = true
    over.emit(won_)

## He has gone past you.
func missed(where: Vector3) -> void:
    sound("past", where, .8)
    stir(.05)

## And he has not.
func hurt(face: bool, heavy: bool) -> void:
    combat.hurt = 1. if heavy else .75
    sound("face" if face else "ribs", head.global_position + Vector3.DOWN * (.1 if face else .5), 1.)
    for i in 2:
        carry.buzz(i, 1., .20 if heavy else .13)
    stir(.3)
    cheer("ooh" if heavy or randf() < .35 else "")
    if fists.daze >= 1.:
        _lost()

func won() -> void:
    cheer("win")
    stir(1.)
    _ends(true)

func _lost() -> void:
    cheer("win")
    stir(1.)
    _ends(false)
    await life.floored(room.to_global(FLOOR), room.global_basis * Vector3(.55, 0, -1).normalized(), func() -> void:
        fists.daze = 0.
        fists.breath = 1.
        boxer.leave()
        boxer.global_position = boxer.post)
