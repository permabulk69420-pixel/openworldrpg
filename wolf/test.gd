extends Node3D
## Standalone practice encounter. The player's view always belongs to player.gd.
const Player := preload("res://player/player.gd")
const Hands := preload("res://player/hands.gd")
const Wolf := preload("wolf.gd")
const GRIPS := preload("res://player/hands/grips.gd").GRIPS
const Feel := preload("res://combat/feel.gd")
@onready var player: Player = $Player
@onready var hands: Hands = $Player/Origin/Hands
@onready var wolf: Wolf = $Wolf
@onready var sword: Node3D = $Sword
@onready var shield: MeshInstance3D = $Shield
var flash := MeshInstance3D.new()
var hurt := 0.
var slash := 1.
var brace := 0.
var bites := 0
var restart := -1.

func _ready() -> void:
    # After walking but before checking the wolf's jaw and sword contacts.
    process_physics_priority = 1
    process_priority = 10
    var paint := ShaderMaterial.new()
    paint.shader = preload("res://combat/sword.gdshader")
    paint.set_shader_parameter("albedo", preload("res://combat/sword_albedo.jpg"))
    paint.set_shader_parameter("relief", preload("res://combat/sword_normal.jpg"))
    for part: MeshInstance3D in sword.find_children("*", "MeshInstance3D", true, false):
        part.material_override = paint
    if not player.immersive:
        player.head.rotation.x = -.27
        player.head.fov = 83.
    flash.mesh = QuadMesh.new()
    flash.mesh.size = Vector2(1.6, 1.6)
    flash.material_override = ShaderMaterial.new()
    flash.material_override.shader = preload("res://combat/hurt.gdshader")
    flash.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    flash.position.z = -.3
    flash.visible = false
    player.head.add_child(flash)
    if AudioServer.get_driver_name() != "Dummy":
        $Forest.play()
    _connect_wolf()
    _equip(0.)

func _connect_wolf() -> void:
    wolf.process_physics_priority = 2
    wolf.bitten.connect(_bite)
    wolf.blocked.connect(_pulse.bind(player.left))
    wolf.wounded.connect(func(_hp: int): _pulse(player.right))
    wolf.defeated.connect(func():
        _pulse(player.right)
        restart = 5.)

func _pulse(hand: XRController3D) -> void:
    if player.immersive and hand.get_has_tracking_data():
        hand.trigger_haptic_pulse(&"haptic", 0., .5, .115, 0.)

func _bite() -> void:
    hurt = 1.
    bites += 1
    _pulse(player.left)
    _pulse(player.right)
    if bites >= 3:
        wolf.active = false
        restart = 3.

func _repeat() -> void:
    var facing := -player.head.global_basis.z
    facing.y = 0.
    facing = facing.normalized()
    var start := player.position + facing * 5.6
    if start.length() > 7.8:
        start = player.position - player.position.normalized() * 5.6
    wolf.queue_free()
    wolf = preload("wolf.tscn").instantiate()
    wolf.position = Vector3(start.x, .012, start.z)
    wolf.rotation.y = atan2(start.x-player.position.x, start.z-player.position.z)
    wolf.player = player
    wolf.head = player.head
    wolf.sword = sword
    wolf.shield = shield
    add_child(wolf)
    _connect_wolf()
    restart = -1.
    bites = 0

func _input(event: InputEvent) -> void:
    if not is_node_ready() or player.immersive:
        return
    if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
        if slash >= .63:
            slash = 0.

func _physics_process(delta: float) -> void:
    if restart >= 0.:
        restart -= delta
        if restart <= 0.:
            _repeat()
    hurt = move_toward(hurt, 0., delta * 2.4)
    flash.visible = hurt > 0.
    if flash.visible:
        flash.material_override.set_shader_parameter("much", hurt)
    var tip := sword.global_transform * (Vector3.UP * .885)
    var tracked := sword.visible
    _equip(delta)
    var moved := tip.distance_to(sword.global_transform * (Vector3.UP * .885))
    if tracked and sword.visible and moved > Feel.SWISH * delta and moved < 32. * delta:
        if not $Swish.playing and AudioServer.get_driver_name() != "Dummy":
            $Swish.global_position = sword.global_position
            $Swish.play()

func _equip(delta: float) -> void:
    if player.immersive:
        var left := player.left
        shield.visible = left.get_has_tracking_data()
        if shield.visible:
            var aim: Basis = (left.global_basis * hands.grip_to_forward[0]).orthonormalized()
            shield.global_transform = Transform3D(aim, left.global_position - aim.z * .08)
        var right := player.right
        sword.visible = right.get_has_tracking_data()
        if sword.visible:
            var grip := right.global_basis.orthonormalized()
            var ahead := -(grip * hands.grip_to_forward[1]).z
            var along := -grip.z
            var axis := along.cross(ahead)
            if axis.length() > .01:
                along = along.rotated(axis.normalized(), Feel.TILT)
            var edge := ahead.slide(along).normalized() if axis.length() > .01 else grip.x
            sword.global_transform = Transform3D(Basis(edge, along, edge.cross(along)), right.global_position)
    else:
        slash += delta
        var up := Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
        brace = move_toward(brace, float(up), delta * 6.5)
        _desktop(brace, slash)

func _process(_delta: float) -> void:
    if not player.immersive:
        return
    for i in 2:
        var grip: Dictionary = GRIPS["left" if i == 0 else "right"].sword
        var handle := sword.global_transform if i else shield.global_transform.translated_local(Vector3.BACK*.08)
        hands.grasp[i] = grip.bends
        hands.hands[i].global_transform = handle * (grip.lies as Transform3D).affine_inverse()

func _desktop(guard: float, time: float) -> void:
    var view := Transform3D(player.global_basis, player.head.global_position)
    # Draw the shield back to clear the left end of the follow-through.
    var withdraw := smoothstep(.082, .262, time) * (1. - smoothstep(.38, .65, time))
    var lift := smoothstep(0., 1., guard) * (1. - withdraw)
    var board := Vector3(-.455, -.723, -.445).lerp(Vector3(-.063, -.61, -.502), lift)
    board = board.lerp(Vector3(-.57, -.84, -.216), withdraw)
    shield.global_transform = view * Transform3D(Basis(Vector3.UP, -.45*(1.-lift)), board)
    # Come across and down through muzzle height, return to guard on the right.
    var swing := smoothstep(.084, .335, time)
    var follow := smoothstep(.34, .625, time)
    var reach := sin(PI * swing)
    var hilt := Vector3(.391, -.44, -.388).lerp(Vector3(-.27, -.79, -.42), swing*(1.-follow))
    hilt.z -= .19 * reach + .171 * smoothstep(.53, .91, swing) * (1.-follow)
    var dir := Vector3(.32, .72, -.61).lerp(Vector3(-.91, -.54, -.32), swing * (1.-follow))
    dir += Vector3(.23, -.69, -.51) * reach
    dir.x += 1.22 * sin(PI * follow)
    var pitch := clampf(player.head.rotation.x + .42, -.61, .17)
    dir = dir.normalized().rotated(Vector3.RIGHT, pitch)
    var edge := Vector3(-1., -.7, 0.).slide(dir).normalized()
    sword.global_transform = view * Transform3D(Basis(edge, dir, edge.cross(dir)), hilt)
