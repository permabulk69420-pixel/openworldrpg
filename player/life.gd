extends Node3D
## How badly hurt you are. Blows add up. There is no bar for it: the edges of sight go dark and red and you hear your heart.
## Food helps a little and Marta's draught a lot, a night's sleep mends everything, and in time some of it mends by itself.
## When it is too much you go down, and wake up in your bed at Dorota's the next morning with everything you had.

# What it costs somebody with no armour on. A good one to the head is the end of it, and so are three to the body.
const HEAD := 1.
const BODY := .36
const HEAVY := .60 # to the body, with his whole weight in it
const LIMB := .22 # an arrow in the leg
const GRAZE := .12 # it came too slowly to go in
const MENDS := 1. / (15. * 60.) # of all of it, in a second
const SPARED := .55 # seconds after a blow in which another does nothing
const NUMB := .22 # up to here there is nothing to see
const RINGS := 7
const SIDES := 48

@export var doors: Node3D
@export var day: Node3D
@export var player: CharacterBody3D
@export var head: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var things: Node3D
@export var wear: Node
@export var law: Node3D

var wounds := 0. # 1 is as much as you can take
var spared := 0.
var beat := 0. # where the heart is between two strokes
var pound := 0.
var down := false
var daze := 0. # from fists, which leave no wound behind
var veil := MeshInstance3D.new()
var paint := ShaderMaterial.new()
var heart := AudioStreamPlayer.new()
signal fell

func _ready() -> void:
    process_priority = 16
    veil.mesh = _ring()
    paint.shader = preload("veil.gdshader")
    paint.render_priority = 125
    veil.material_override = paint
    veil.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    veil.position.z = -.3
    veil.visible = false
    head.add_child(veil)
    heart.stream = preload("res://combat/sound/heart.wav")
    heart.max_polyphony = 2
    add_child(heart)
    things.eaten.connect(mend)
    # The middle of the scene knows nobody. Whoever wants to hurt you asks for this.
    add_to_group(&"life")

## Only a rim, open in the middle: what is clear costs nothing to draw. UV.x says how far out a corner is.
func _ring() -> ArrayMesh:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in RINGS:
        for k in SIDES:
            var a := TAU * k / SIDES
            st.set_uv(Vector2(i / float(RINGS - 1), 0))
            st.add_vertex(Vector3(cos(a), sin(a), 0.))
    for i in RINGS - 1:
        for k in SIDES:
            var p := i * SIDES + k
            var q := i * SIDES + (k + 1) % SIDES
            for j: int in [p, q, p + SIDES, q, q + SIDES, p + SIDES]:
                st.add_index(j)
    var mesh := st.commit()
    mesh.custom_aabb = AABB(Vector3(-2, -2, -.1), Vector3(4, 4, .2))
    return mesh

## A blow with something that means it. Says whether it told.
func hit(much: float, _from := Vector3.INF, where := &"body") -> bool:
    if down or spared > 0. or doors.busy:
        return false
    spared = SPARED
    wounds += much * wear.leaves(where)
    if where == &"head" and wear.on.has(&"head"):
        combat.noise.play("clang", head.global_position + Vector3.UP * .1, .7, .8)
    combat.hurt = 1.
    combat.noise.play("struck", head.global_position + Vector3.DOWN * .25, 1.)
    for i in 2:
        carry.buzz(i, 1., .22)
    if wounds >= 1.:
        _fall()
    return true

## With wooden swords nobody goes down.
func bruise(much: float) -> void:
    wounds = maxf(wounds, minf(wounds + much, .30))

func mend(much: float) -> void:
    wounds = maxf(0., wounds - much)

## In a word, for the book. Nothing if there is nothing the matter.
func feels() -> String:
    return "" if wounds < .12 else ("Bruised" if wounds < .35 else ("Hurt" if wounds < .65 else "Badly hurt"))

func _process(delta: float) -> void:
    spared -= delta
    if not down:
        wounds = maxf(0., wounds - delta * MENDS)
    var bad := maxf(clampf((wounds - NUMB) / (1. - NUMB), 0., 1.), smoothstep(.12, 1., daze) * .9)
    pound = maxf(0., pound - delta * 3.2)
    veil.visible = bad > 0. and not down
    if not veil.visible:
        beat = 0.
        return
    beat += delta / lerpf(1.15, .58, bad)
    if beat >= 1.:
        beat -= 1.
        pound = 1.
        if bad > .22:
            heart.volume_db = linear_to_db(clampf(bad * 1.1, .1, 1.)) - 1.
            heart.play()
    paint.set_shader_parameter("much", bad)
    paint.set_shader_parameter("pound", pound)

## Your legs go. Then it is dark, and then it is morning.
func _fall() -> void:
    down = true
    doors.busy = true
    player.set_physics_process(false)
    player.velocity = Vector3.ZERO
    fell.emit()
    var origin: Node3D = head.get_parent()
    var was := origin.position.y
    var sink := create_tween()
    sink.tween_property(origin, "position:y", was - .45, .5).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
    await get_tree().create_timer(.22).timeout
    await doors.fade(1.)
    await get_tree().create_timer(1.6).timeout
    var caught: bool = law.catches()
    get_tree().call_group(&"foes", &"forget")
    player.stand_up()
    var bed := preload("res://talk/opening.gd")
    var inn: Array = doors.outside.filter(func(d: Object) -> bool: return d.room == "inn")
    if caught:
        await law.out() # it was a guard
    else:
        day.skip_to(bed.HOUR)
    if inn and not doors.room and not caught:
        await doors._go_in(inn[0])
        doors._stand(doors.room.to_global(bed.BED), doors.room.global_basis * Vector3(-1., 0., -.33).normalized())
    wounds = 0.
    veil.visible = false
    await doors.settle()
    player.set_physics_process(true)
    down = false
    await get_tree().create_timer(.5).timeout
    # The eyes open, close, and open.
    for to: Array in [[.45, .7], [1., .3], [0., 1.1]]:
        await _lids(to[0], to[1])
    doors.busy = false

## Put on your back by a fist: you come to in the same room, where they have dragged you, sore and no worse. `then` is done
## while it is dark.
func floored(where: Vector3, look: Vector3, then: Callable) -> void:
    if down or doors.busy:
        return
    down = true
    doors.busy = true
    player.set_physics_process(false)
    player.velocity = Vector3.ZERO
    var origin: Node3D = head.get_parent()
    var was := origin.position.y
    var sink := create_tween()
    sink.tween_property(origin, "position:y", was - .45, .45).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
    await get_tree().create_timer(.18).timeout
    await doors.fade(1.)
    await get_tree().create_timer(2.2).timeout
    player.stand_up()
    then.call()
    wounds = maxf(wounds, .20)
    doors._stand(where, look)
    player.set_physics_process(true)
    down = false
    for to: Array in [[.45, .6], [1., .3], [0., .9]]:
        await _lids(to[0], to[1])
    doors.busy = false

func _lids(to: float, long: float) -> void:
    var from: float = doors.shade
    var t := 0.
    while t < long:
        t += get_process_delta_time()
        doors.shade = lerpf(from, to, smoothstep(0., 1., t / long))
        doors.dark.visible = doors.shade > .004
        (doors.dark.material_override as ShaderMaterial).set_shader_parameter("much", doors.shade)
        await get_tree().process_frame
