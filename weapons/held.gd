extends Node3D
## The Grip marker uses the avatar convention, +X through the knuckles and +Y towards the thumb.
const Hands := preload("res://player/hands.gd")
const GRIPS := preload("res://player/hands/grips.gd").GRIPS
const Feel := preload("res://combat/feel.gd")

@export var is_shield := false
@onready var grip: Marker3D = $Grip

## Call in physics before testing blade or shield contacts.
func track(hands: Hands, side: int) -> void:
    var controller := hands.controllers[side]
    visible = controller.get_has_tracking_data()
    if visible:
        global_transform = target(controller.global_transform, hands.grip_to_forward[side])

func target(controller: Transform3D, grip_to_forward: Basis) -> Transform3D:
    var fist := controller.basis.orthonormalized()
    var aim := (fist * grip_to_forward).orthonormalized()
    if is_shield:
        # Face the board along the aim ray. Place its handle exactly over the grip sensor.
        return Transform3D(aim, controller.origin - aim * grip.position)
    # Same forward lean and leading edge as combat.gd. Keep a valid frame if the
    # OpenXR runtime supplies identical grip and aim rays during acquisition.
    var along := -fist.z
    var forward := -aim.z
    var axis := along.cross(forward)
    var edge := fist.x
    if axis.length_squared() > .0001:
        along = along.rotated(axis.normalized(), Feel.TILT)
        edge = axis.normalized().cross(along)
    return Transform3D(Basis(edge, along, edge.cross(along)), controller.origin)

## Call after hands.gd in the render loop. The same measured round grasp fits both handles.
func fit_hand(hands: Hands, side: int) -> void:
    if not visible:
        hands.grasp[side] = {}
        return
    var fit: Dictionary = GRIPS["left" if side == 0 else "right"].sword
    # Seat the fingers on the frame tracking starts or resumes.
    if hands.grasp[side].is_empty():
        hands.hands[side].pose(Vector3.ZERO, 1., Transform3D.IDENTITY, fit.bends, 1.)
    hands.grasp[side] = fit.bends
    hands.hands[side].global_transform = grip.global_transform * (fit.lies as Transform3D).affine_inverse()
