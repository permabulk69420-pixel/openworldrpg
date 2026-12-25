extends Node3D
## The fire on a torch, and its light. It is lit when it comes out of the bag, burns on when it is put down, and goes out
## in the bag. There is one such light: when several burn, the nearest gives it.

const Fire := preload("res://world/fire.gd")
const TOP := Vector3(-.006, .345, .001) # where the flames stand on the model

static var all: Array[Node3D] = []
static var light := Vector4.ZERO # where it is, and how strong
var fire: Node3D
var grown := 0. # how far it has caught
var clock := randf() * 50.
var was := Vector3.INF
var lean := Vector3.ZERO

func _ready() -> void:
    process_mode = Node.PROCESS_MODE_PAUSABLE
    process_priority = 20
    top_level = true
    fire = Fire.new()
    fire.wide = Vector2(.026, .026)
    fire.tall = .21
    fire.tongues = 8
    fire.sparks = 5
    fire.bed = false
    fire.leads = false
    fire.loud = -14.
    add_child(fire)
    all.append(self)

func _exit_tree() -> void:
    all.erase(self)
    if all.is_empty():
        _shine(Vector4.ZERO)

func _process(delta: float) -> void:
    delta = clampf(delta, .001, .05)
    clock += delta
    grown = minf(grown + delta / .7, 1.)
    var at: Vector3 = get_parent().to_global(TOP)
    if was == Vector3.INF or was.distance_to(at) > 2.:
        was = at
    # The flames stand up whichever way the stick is held, and trail behind when it is moved.
    lean = lean.lerp(((was - at) / delta * .22).limit_length(1.1), 1. - exp(-delta * 9.))
    was = at
    var up := (Vector3.UP + lean).normalized()
    var side := up.cross(Vector3.BACK).normalized()
    global_transform = Transform3D(Basis(side, up, side.cross(up)), at)
    fire.heat = grown * (1. + .3 * lean.length())
    var eye := get_viewport().get_camera_3d()
    var near := all.all(func(t: Node3D) -> bool: return t == self or t.global_position.distance_to(eye.global_position) >= at.distance_to(eye.global_position)) if eye else true
    if near:
        # By day, and in a room with lights of its own, the eye makes less of it.
        var burns := grown * lerpf(.35, 1., clampf((Fire.eyes - 1.) / 1.7, 0., 1.)) * (1. + .07 * sin(clock * 9.1) * sin(clock * 5.3 + 1.) + .05 * sin(clock * 17.3 + 2.) + .03 * sin(clock * 31.))
        var from := at + up * .11
        _shine(Vector4(from.x, from.y, from.z, burns))

static func _shine(to: Vector4) -> void:
    light = to
    RenderingServer.global_shader_parameter_set(&"torch", to)
