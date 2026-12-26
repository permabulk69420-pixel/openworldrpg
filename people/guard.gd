extends "res://people/person.gd"
## A guard. They walk their rounds day and night, keeping to the right of the street, and carry a torch when it is dark.
## The round goes on when the player is too far off to see it. One without a way to go stands where he is.

const Torch := preload("res://things/torch.gd")
const Things := preload("res://things/things.gd")
const SPEED := 1.05 # what the clip walks at
const DUSK := Vector2(6., 20.2) # between these he needs no light

var way: PackedVector3Array # the points of the round; y is how long he stands there
var next := 1
var rest := 0.
var stick: Node3D

func _process(delta: float) -> void:
    if way.is_empty():
        way = get_meta("way", PackedVector3Array())
    super(delta)
    if away >= GONE:
        if way:
            _go(delta)
        return
    var dark: bool = world.hour > DUSK.y or world.hour < DUSK.x
    if dark != (stick != null) and unseen():
        if dark:
            _light()
        else:
            _douse()

func act(delta: float) -> void:
    var after := "_torch" if stick else ""
    if way.is_empty() or rest > 0. or _blocked():
        rest -= delta
        play("idle" + after)
        return
    play("walk" + after)
    _go(delta)
    settle()

## One step along the round.
func _go(delta: float) -> void:
    if rest > 0.:
        rest -= delta
        return
    var to := way[next] - global_position
    to.y = 0.
    rotation.y = lerp_angle(rotation.y, atan2(to.x, to.z), 1. - exp(-delta * 3.))
    var on := Vector3(sin(rotation.y), 0, cos(rotation.y)) if away < GONE else to.normalized()
    global_position += on * SPEED * delta
    if to.length() < .6:
        rest = way[next].y * randf_range(.8, 1.3)
        next = (next + 1) % way.size()

## Somebody stands in front of him. When two guards meet, one waits for the other.
func _blocked() -> bool:
    var ahead := global_basis.z
    var there: Array[Vector3] = [player.global_position]
    for other: Node3D in get_parent().get_children():
        if other.get_script() == get_script() and String(other.name) < String(name):
            there.append(other.global_position)
    for p in there:
        var to := p - global_position
        to.y = 0.
        if to.length() < 1.5 and to.normalized().dot(ahead) > .4:
            return true
    return false

func unseen() -> bool:
    var to := global_position - player.global_position
    to.y = 0.
    return away > 75. or not visible or to.normalized().dot(-player.global_basis.z) < .35

## Into the left hand, where the clips have closed the fingers for it.
func _light() -> void:
    var at := func(bone: String) -> Vector3: return skeleton.get_bone_global_rest(skeleton.find_bone(bone + "_l")).origin
    var wrist: Vector3 = at.call("hand")
    var along: Vector3 = (at.call("middle_01") - wrist).normalized()
    var over: Vector3 = (at.call("index_01") - at.call("pinky_01")).normalized()
    var palm := along.cross(over).normalized()
    if (at.call("thumb_03") - wrist).dot(palm) < 0.:
        palm = -palm
    var up: Vector3 = ((over - along * along.dot(over)).normalized() + along * .22).normalized()
    var side := up.cross(palm).normalized()
    var held := Transform3D(Basis(side, up, side.cross(up)), wrist + along * .072 + palm * .034 - up * .03)
    var on := BoneAttachment3D.new()
    on.name = "Torch"
    skeleton.add_child(on)
    on.bone_name = "hand_l"
    var paint := ShaderMaterial.new()
    paint.shader = preload("res://things/thing.gdshader")
    paint.set_shader_parameter("albedo", load("res://things/things_albedo.jpg"))
    stick = Things.model(&"torch", paint)
    on.add_child(stick)
    stick.transform = skeleton.get_bone_global_rest(skeleton.find_bone("hand_l")).affine_inverse() * held
    var fire := Torch.new()
    stick.add_child(fire)
    fire.process_mode = Node.PROCESS_MODE_INHERIT
    # He is to be seen coming by it from the other end of the street.
    for mesh: MeshInstance3D in on.find_children("*", "MeshInstance3D", true, false):
        mesh.visibility_range_end = GONE

func _douse() -> void:
    stick.get_parent().queue_free()
    stick = null

func _notification(what: int) -> void:
    # The player has gone indoors, where this one's light must not follow him.
    if what == NOTIFICATION_DISABLED and stick:
        _douse()
