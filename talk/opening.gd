extends Node
## How it begins: in the dark, with a voice. The eyes open on a room at the inn, and Dorota is standing there. What she knows
## is in folk.gd, under "waking".

const HOUR := 8.
const BED := Vector3(-.12, 3.04, 2.95) # beside it, looking into the room
const HER := Vector3(-1.62, 3.04, 2.45)
const SITS := .52 # how much lower the eyes are while one sits on the edge of the bed

@export var doors: Node3D
@export var talk: Node3D
@export var day: Node3D
@export var player: CharacterBody3D
@export var head: Node3D

func _ready() -> void:
    if OS.has_environment("SKIP_OPENING"):
        return
    doors.busy = true
    _lids(1.)
    _begin.call_deferred()

func _begin() -> void:
    day.set_hour(HOUR)
    var inn: Array = doors.outside.filter(func(d: Object) -> bool: return d.room == "inn")
    if inn.is_empty():
        _lids(0.)
        doors.busy = false
        return
    # Until the headset knows where the head is, there is no telling which way it faces.
    var wait := 0.
    while player.immersive and head.position.length() < .2 and wait < 20.:
        await get_tree().process_frame
        wait += get_process_delta_time()
    await doors._go_in(inn[0])
    var room: Node3D = doors.room
    var her: Node3D = room.seats.filter(func(p: Node3D) -> bool: return p.kind == "innkeeper")[0]
    her.position = HER
    her.rotation.y = atan2(BED.x - HER.x, BED.z - HER.z)
    her.habit = "idle"
    her.set_meta("talks", "waking")
    room._light(her)
    doors._stand(room.to_global(BED), room.global_basis * Vector3(-1., 0., -.33).normalized())
    var origin: Node3D = head.get_parent()
    origin.position.y = -SITS
    await get_tree().create_timer(1.6).timeout
    talk.speak(her, "Easy now. Don't sit up too fast.")
    await get_tree().create_timer(.5).timeout
    # They open a little, fall shut, and open again.
    await _to(.55, .9)
    await _to(1., .35)
    await get_tree().create_timer(.25).timeout
    await _to(.12, 1.1)
    await _to(.8, .22)
    await _to(0., .5)
    await get_tree().create_timer(1.6).timeout
    # And up, behind closed eyes.
    await _to(1., .45)
    origin.position.y = 0.
    await get_tree().create_timer(.3).timeout
    await _to(0., .7)
    doors.busy = false

func _lids(to: float) -> void:
    doors.shade = to
    doors.dark.visible = to > .004
    (doors.dark.material_override as ShaderMaterial).set_shader_parameter("much", to)

func _to(to: float, long: float) -> void:
    var from: float = doors.shade
    var t := 0.
    while t < long:
        t += get_process_delta_time()
        _lids(lerpf(from, to, smoothstep(0., 1., t / long)))
        await get_tree().process_frame
