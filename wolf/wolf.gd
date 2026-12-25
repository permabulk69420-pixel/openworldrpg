extends CharacterBody3D
## One independent wolf. Feet at the origin, nose along local -Z.
## Connect bitten to the game's damage and defeated to the quest objective.

signal bitten
signal blocked
signal missed
signal wounded(remaining: int)
signal defeated
signal committed(direction: Vector3)

const Feel := preload("res://combat/feel.gd")
const Blade := preload("res://combat/blade.gd")
const GROWL := preload("res://wolf/growl.wav")
const WOOD := preload("res://combat/sound/wood_0.wav")
const THUD := preload("res://combat/sound/thump_0.wav")
const CUT := preload("res://combat/sound/chop_1.wav")
const LAND := preload("res://combat/sound/earth_0.wav")
const LAUNCH := 3.05
const STAND_OFF := .88
const JAW := .104

enum { REST, HUNT, CROUCH, LEAP, RECOVER, PARRY, BACK, HURT, DOWN }

## Optional World from main.tscn, for local sunlight, shade and lamps.
@export var world: Node3D
@export var player: CharacterBody3D
@export var head: Node3D
## Assign the game's combat node OR the standalone test sword. Its local +Y is the blade.
@export var combat: Node
@export var sword: Node3D
## Centre of the round shield. Face local -Z towards the wolf.
@export var shield: Node3D
@export var shield_radius := .326
@export_range(1, 10) var vitality := 2
@export var notice_distance := 9.
@export var active := true

@onready var skeleton: Skeleton3D = $Model/Timber/Skeleton3D
@onready var solid: CollisionObject3D = self
@onready var clips: AnimationPlayer = $Model/AnimationPlayer
@onready var hp := vitality
@onready var voice: AudioStreamPlayer3D = $Voice
@onready var contact: AudioStreamPlayer3D = $Contact

var pelt := ShaderMaterial.new()
var guard := ShaderMaterial.new()
var light_time := 0.
var settled := false
var state := REST
var elapsed := 0.
var direction := Vector3.FORWARD
var travel := 0.
var previous_jaw := Vector3.ZERO
var last_blade := Transform3D.IDENTITY
var tracking := false
var arc := 0.
var sample_time := 0.
var cooldown := 0.
var spent := false

func _ready() -> void:
    pelt.shader = preload("pelt.gdshader")
    pelt.set_shader_parameter("coat", preload("timber.jpg"))
    $Model/Timber/Skeleton3D/Pelt.material_override = pelt
    guard.shader = preload("guard.gdshader")
    guard.set_shader_parameter("fibers", preload("guard.png"))
    var fur: MeshInstance3D = $Model/Timber/Skeleton3D/Guard
    fur.material_override = guard
    fur.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    fur.visibility_range_end = 10.
    fur.visibility_range_end_margin = 1.
    for clip in [&"idle", &"run", &"stalk"]:
        clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
    # Pose and collision checks sample the same physics tick, even at low render rates.
    clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
    _enter(REST, &"idle")
    clips.advance(0.)

func _enter(next: int, clip: StringName, blend := .1, speed := 1.) -> void:
    state = next
    elapsed = 0.
    clips.play(clip, blend, speed, speed < 0.)

func _sound(source: AudioStreamPlayer3D, effect: AudioStream, pitch := 1.) -> void:
    source.stream = effect
    source.pitch_scale = pitch
    # Skip playback when the test runner has no audio device.
    if AudioServer.get_driver_name() != "Dummy":
        source.play()

func _bone(key: String) -> Transform3D:
    return skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone(key))

func _jaw() -> Vector3:
    return _bone("Head") * Vector3(0., -.049, -.327)

## Same capsule and bone convention as the hunting bow on main.
func body() -> Array:
    var chest := _bone("Chest")
    var neck := _bone("Neck")
    var skull := _bone("Head")
    return [
        ["head", skull.origin, skull * Vector3(0., 0., -.31), .125, "Head"],
        ["neck", neck.origin, skull.origin, .157, "Neck"],
        ["body", chest * Vector3(0., 0., .41), chest * Vector3(0., -.024, -.29), .202, "Chest"]
    ]

func shot(part: Array, _where: Vector3, _way: Vector3, fast: float) -> bool:
    if state == DOWN or fast < 9.:
        return false
    _damage(hp if part[0] == "head" and fast >= 18. else 1)
    return state == DOWN

func _damage(amount: int) -> void:
    hp = maxi(0, hp - amount)
    voice.stop()
    if hp == 0:
        settled = false
        _enter(DOWN, &"fall", .14)
        defeated.emit()
    else:
        _enter(HURT, &"hurt", .085)
        wounded.emit(hp)

func _clear(a: Vector3, b: Vector3) -> bool:
    var query := PhysicsRayQueryParameters3D.create(a, b, collision_mask, [get_rid(), player.get_rid()])
    return get_world_3d().direct_space_state.intersect_ray(query).is_empty()

func _physics_process(delta: float) -> void:
    if combat and combat.still:
        tracking = false
        return
    if world:
        light_time -= delta
        if light_time <= 0.:
            var light: Vector3 = world.light_at(global_position + Vector3.UP * .8)
            light.y = maxf(light.y, .4)
            pelt.set_shader_parameter("shade", light)
            guard.set_shader_parameter("shade", light)
            light_time = .2
    elapsed += delta
    cooldown = maxf(0., cooldown - delta)
    if state == DOWN:
        clips.advance(delta)
        if elapsed >= 1.1:
            set_physics_process(false)
        return
    if not active or not is_instance_valid(player):
        if state != REST:
            voice.stop()
            _enter(REST, &"idle")
        clips.advance(delta)
        tracking = false
        settled = false
        return
    var target := head.global_position if head else player.global_position + Vector3.UP * 1.6
    var offset := target - global_position
    offset.y = 0.
    var distance := offset.length()
    var aim := offset.normalized()
    var pace := Vector3.ZERO
    var eye := global_position + .74 * Vector3.UP
    if state in [REST, HUNT, BACK]:
        if distance > notice_distance * 1.45:
            if state != REST:
                _enter(REST, &"idle")
        elif distance > .01:
            rotation.y = rotate_toward(rotation.y, atan2(-aim.x, -aim.z), delta * 4.5)
    match state:
        REST:
            if distance <= notice_distance and elapsed >= .65 and _clear(eye, target):
                _enter(HUNT, &"stalk", .18)
        HUNT:
            var seen := _clear(eye, target) and _clear(eye, Vector3(target.x, player.global_position.y + .82, target.z))
            if not seen:
                _enter(REST, &"idle")
            elif distance < 1.55:
                _enter(BACK, &"stalk", .14, -1.35)
            elif distance <= LAUNCH and aim.dot(-global_basis.z) > .97 and is_on_floor():
                # Commit to this line and distance before the tell. No midair tracking.
                direction = aim
                rotation.y = atan2(-aim.x, -aim.z)
                travel = distance - STAND_OFF
                _enter(CROUCH, &"crouch", .12)
                _sound(voice, GROWL)
                committed.emit(direction)
            elif distance > LAUNCH:
                var run := distance > 4.45
                var cycle := &"run" if run else &"stalk"
                if clips.current_animation != cycle:
                    clips.play(cycle, .16)
                pace = aim * (2.55 if run else 1.06) * maxf(0., aim.dot(-global_basis.z))
        CROUCH:
            if elapsed >= clips.get_animation(&"crouch").length:
                _enter(LEAP, &"pounce", .04)
                previous_jaw = _jaw()
        LEAP:
            var duration := clips.get_animation(&"pounce").length
            var step := minf(delta, maxf(0., duration - elapsed + delta))
            pace = direction * (travel / duration * step / delta)
        PARRY, RECOVER:
            if state == PARRY:
                pace = -direction * maxf(0., .95 - 5. * elapsed)
            var clip := &"parry" if state == PARRY else &"recover"
            if elapsed >= clips.get_animation(clip).length:
                _enter(BACK, &"stalk", .16, -1.35)
        HURT:
            if elapsed >= clips.get_animation(&"hurt").length:
                _enter(RECOVER, &"recover", .16)
        BACK:
            pace = -aim * 1.43
            if distance >= LAUNCH - .1 or elapsed > 1.85:
                _enter(HUNT, &"stalk", .12)
                pace = Vector3.ZERO

    velocity = pace + Vector3.UP * (minf(0., velocity.y) - 16. * delta)
    move_and_slide()
    settled = is_on_floor()
    clips.advance(delta)
    if state == LEAP:
        _pounce(target)
    _sword(delta)

func _pounce(target: Vector3) -> void:
    var jaw := _jaw()
    var chest := global_position + Vector3.UP * .72
    var low := Vector3(target.x, player.global_position.y + .32, target.z)
    var pair := Geometry3D.get_closest_points_between_segments(previous_jaw, jaw, low, target)
    if is_on_wall() or not _clear(chest, jaw):
        _land()
    elif _shield_hit(previous_jaw, jaw):
        _enter(PARRY, &"parry", .17)
        _sound(contact, WOOD, .82)
        blocked.emit()
    elif pair[0].distance_to(pair[1]) < JAW + .20 and _clear(chest, pair[1]):
        _enter(RECOVER, &"recover", .16)
        _sound(contact, THUD, .91)
        if combat:
            combat.hurt = 1.
        bitten.emit()
    elif elapsed >= clips.get_animation(&"pounce").length:
        _land()
    previous_jaw = jaw

func _land() -> void:
    _enter(RECOVER, &"recover", .08)
    _sound(contact, LAND, .84)
    missed.emit()

func _shield_hit(a: Vector3, b: Vector3) -> bool:
    if not is_instance_valid(shield) or not shield.is_visible_in_tree():
        return false
    var normal := -shield.global_basis.z.normalized()
    if normal.dot(-direction) < .45:
        return false
    var center := shield.global_position
    var start := (a - center).dot(normal)
    var end := (b - center).dot(normal)
    if start < -.02 or end > JAW:
        return false
    var point := a.lerp(b, clampf(start / maxf(.00001, start - end), 0., 1.))
    return (point - center).slide(normal).length() <= shield_radius + .04 and _clear(a, point)

func _sword(delta: float) -> void:
    if combat and combat.state == combat.HELD:
        _sweep(combat.sword.pose(), delta)
    elif sword and sword.is_visible_in_tree():
        _sweep(sword.global_transform, delta)
    else:
        tracking = false

func _sweep(now: Transform3D, delta: float) -> void:
    # More than one physics tick may sample the same rendered sword pose.
    sample_time += delta
    if tracking and sample_time < .05 and last_blade.is_equal_approx(now):
        return
    delta = sample_time
    sample_time = 0.
    var before := last_blade
    last_blade = now
    var tip := Vector3.UP * Blade.TIP
    var length := (now * tip).distance_to(before * tip)
    # Don't turn tracking dropouts, locomotion or a resting blade into cuts.
    if not tracking or length < delta * Feel.CUT * .55 or length > delta * 32.:
        tracking = true
        spent = false
        arc = 0.
        return
    # CUT_ARC is angular travel. Sprinting with the sword held still must not count.
    arc += before.basis.y.angle_to(now.basis.y)
    if spent or cooldown > 0. or arc < Feel.CUT_ARC or length < delta * Feel.CUT:
        return
    if now.origin.distance_squared_to(global_position) > 7.:
        return
    var parts := body()
    var steps := maxi(1, ceili(length / .06))
    for k in range(1, steps + 1):
        var pose := before.interpolate_with(now, float(k) / steps)
        for part: Array in parts:
            var pair := Geometry3D.get_closest_points_between_segments(
                pose * (Vector3.UP * Blade.HEEL), pose * tip, part[1], part[2])
            if pair[0].distance_to(pair[1]) < part[3] + .018 and _clear(pose.origin, pair[1]):
                spent = true
                cooldown = .52
                _sound(contact, CUT)
                _damage(1)
                return
