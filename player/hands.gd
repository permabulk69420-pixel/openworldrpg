extends Node3D
## Both hands follow the controllers. Grip closes the fingers and the trigger bends the index.

const Hand := preload("hand.gd")

@onready var controllers: Array[XRController3D] = [$"../Left", $"../Right"]
var hands: Array[Hand] = []
var grip_to_forward: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY]
var grasp: Array[Dictionary] = [{}, {}] # how the fingers of each hand close round what it holds
var fists := false # the index closes with the rest
var points: Array[bool] = [false, false] # at something in the book
var level: Array[bool] = [false, false] # this one keeps to the forward ray, as with an arrow in it
var bent: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY] # how far each is turned from that ray, in the space of its controller
var much: Array[float] = [0., 0.]
const STRAIGHT := deg_to_rad(84.) # from what the fist is closed round to the way the hand lies, when the wrist is straight

func _ready() -> void:
    for i in 2:
        var hand := Hand.new()
        add_child(hand)
        hand.setup(i)
        hand.visible = false
        hands.append(hand)

func glove(on: bool) -> void:
    for hand in hands:
        hand.paint.set_shader_parameter("glove", 1. if on else 0.)

func _process(delta: float) -> void:
    var ease := 1. - exp(-delta * 32.)
    for i in 2:
        _track(i, delta)
        if hands[i].visible and not grasp[i].is_empty():
            hands[i].pose(Vector3.ZERO, ease, Transform3D.IDENTITY, grasp[i], 1.)
        elif hands[i].visible:
            var grip := clampf(controllers[i].get_float(&"grip"), 0., 1.)
            var flex := clampf(controllers[i].get_float(&"trigger"), 0., 1.)
            if fists and grip > .4:
                hands[i].pose(Vector3.ONE * smoothstep(.4, .75, grip), ease)
            elif points[i] and grip < .5:
                hands[i].pose(Vector3(.02 + .20 * flex, .42, .72), ease)
            else:
                hands[i].pose(Vector3(.08 + .92 * flex, maxf(.12 + .48 * flex, grip), .14 + .86 * grip), ease)

## The tip of a finger that points along the ray, wherever the hand is on its way to that.
func tip(i: int) -> Vector3:
    var at := hands[i].global_position
    var space := global_basis.orthonormalized()
    return at + space * (bent[i].inverse() * (space.inverse() * (hands[i].index_tip() - at)))

func _track(i: int, delta: float) -> void:
    var controller := controllers[i]
    var hand := hands[i]
    hand.visible = controller.get_has_tracking_data()
    if not hand.visible:
        return
    # Keep the grip position. Its local axes are device dependent, whereas
    # OpenXR's forward ray matches the -Z convention of these avatar assets.
    # Both transforms are adjusted into the same XROrigin coordinate space.
    var grip := controller.transform
    var tracker := XRServer.get_tracker(controller.tracker) as XRPositionalTracker
    var forward: XRPose = tracker.get_pose(&"aim") if tracker else null
    if forward and forward.has_tracking_data:
        grip_to_forward[i] = grip.basis.inverse() * forward.get_adjusted_transform().basis
    # Retain the last controller-relative correction during a ray dropout.
    # That ray is where one aims. The arm behind it points lower: without this the wrist is bent up all the time.
    var out := grip.basis * grip_to_forward[i]
    var fist := -grip.basis.z.normalized()
    var ahead := -out.z.normalized()
    var over := fist.cross(ahead)
    much[i] = lerpf(much[i], 0. if points[i] or level[i] else 1., 1. - exp(-delta * 14.))
    bent[i] = Basis(over.normalized(), clampf(STRAIGHT - fist.angle_to(ahead), 0., .8) * much[i]) if over.length() > .05 else Basis.IDENTITY
    hand.transform = Transform3D(bent[i] * out, grip.origin)
