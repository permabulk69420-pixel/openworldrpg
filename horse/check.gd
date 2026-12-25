extends SceneTree
## Headless integration checks. Simulate tracked hand poses at the grip input boundary.

const Ride := preload("res://horse/ride.gd")
const Horse := preload("res://horse/horse.gd")
const STEP := 1. / 72.
var failed := 0
var ride: Ride
var horse: Horse
var seen := {}
var level := true

func _initialize() -> void:
    run.call_deferred()

func check(ok: bool, message: String) -> void:
    print("PASS " if ok else "FAIL ", message)
    if not ok:
        failed += 1

func hands(left: float, right: float, n: int, offset := 0., lost := false) -> void:
    for tick in n:
        await physics_frame
        for i in 2:
            var z := left if i == 0 else right
            var p := Vector3((-.18 if i == 0 else .18) + offset, 1.77, -absf(z))
            ride._sample(i, horse.to_global(p), 1. if z > 0. else 0., not lost, STEP)
        ride._advance(STEP)
        seen[horse.gait] = true
        level = level and ride.player.head.global_basis.y.dot(Vector3.UP) > .99999

func run() -> void:
    if change_scene_to_file("res://horse/test.tscn") != OK:
        quit(1)
        return
    await scene_changed
    ride = current_scene.get_node("Ride")
    horse = ride.horse
    ride.set_physics_process(false)
    for i in 10:
        await physics_frame
    var valid := true
    for clip in ["idle", "walk", "trot", "canter", "gallop", "graze", "rear"]:
        valid = valid and horse.clips.has_animation(clip) and horse.clips.get_animation(clip).get_track_count() >= 20
    check(valid, "Seven skeletal animations")
    var faces := 0
    var materials := {}
    for part in ["Bay", "Bridle", "Reins", "Saddle", "Stirrups"]:
        var node: MeshInstance3D = horse.rig.get_node(part)
        faces += node.mesh.surface_get_array_index_len(0) / 3
        materials[node.mesh.surface_get_material(0).albedo_texture] = true
    check(materials.size() == 1 and materials.keys()[0].get_width() == 2048, "Single atlas across five meshes, %d triangles" % faces)
    horse.standing_time = 12.
    await hands(0., 0., 50)
    check(horse.gait == &"graze", "Grazes while unattended")
    horse.rear()
    await hands(0., 0., 90)
    check(horse.gait == &"rear" and not horse.saddle_reached(horse.to_global(Vector3(0,1.45,0))), "No mounting while rearing")
    await hands(0., 0., 124)
    check(horse.gait == &"idle", "Rear finishes in idle")
    ride._sample(0, horse.to_global(Vector3(-1,1.6,0)), 1., true, STEP)
    check(not horse.mounted, "Squeezing out of reach does nothing")
    await hands(0., 0., 2)
    ride.player.global_position = horse.to_global(Vector3(-.83, .01, 0.))
    ride._sample(0, horse.to_global(Vector3(-.36,1.32,0)), 1., true, STEP)
    await hands(.56, .56, 70)
    check(horse.speed == 0., "Outstretched mounting hand cannot launch the horse")
    await hands(.2, .2, 8)
    check(ride.state == Ride.State.RIDING and horse.speed < .01 and horse.held.all(func(h):return h), "Grab saddle and hold both reins at rest")
    check(absf(ride.player.head.global_position.y - 2.34) < .02, "Rider at seat height")
    var at := horse.global_position
    await hands(.59, .59, 226)
    check(horse.speed > 8. and (horse.global_position - at).length() > 10., "Acceleration to gallop and forward travel")
    check(seen.has_all([&"walk", &"trot", &"canter", &"gallop"]), "All four moving gaits")
    await hands(.28,.51,55)
    check(horse.turn_rate > .5, "Pulling left turns left")
    await hands(.51,.28,55)
    check(horse.turn_rate < -.5, "Pulling right turns right")
    var grip: Vector3 = horse.rig.global_transform * horse.rig.get_bone_global_pose(horse.grips[1]).origin
    check(grip.distance_to(horse.targets[1]) < .12, "Right rein follows tracked hand")
    await hands(.31,0.,47,-.23)
    check(horse.turn_rate > .5 and horse.mounted, "One rein remains in control")
    await hands(.31,0.,6,0.,true)
    check(ride.state == Ride.State.RIDING and horse.demand == Vector2.ZERO, "Transient tracking loss brakes without dismount")
    await hands(.2,.2,14)
    await hands(0.,0.,180)
    check(not horse.mounted and ride.player.is_physics_processing() and horse.speed < .01, "Release, brake and return to walking")
    check(ride.player.global_position.distance_to(horse.global_position) > .8, "Safe separation")
    # Tilt only the fixture for the second ride. Exercise pitch and cross slope.
    current_scene.get_node("Ground").rotation = Vector3(.18,0,.11)
    horse.global_transform = Transform3D(Basis.IDENTITY, Vector3.UP * .23)
    ride.player.global_position = Vector3(.92,.24,0)
    await hands(0.,0.,62)
    ride._sample(1, horse.to_global(Vector3(.31,1.41,.04)), 1., true, STEP)
    await hands(.2,.2,62)
    await hands(.43,.43,216)
    check(horse.mounted and horse.floor_height > .5 and horse.model.rotation.x > .1 and horse.model.rotation.z > .05, "Climbs with slope-aligned horse")
    check(level, "Camera stays level through transitions, turns and hills")
    await hands(0.,0.,180)
    check(ride.state == Ride.State.WALKING and ride.player.is_on_floor(), "Back on foot on the hillside")
    await desktop()
    print("Checks completed, failures=", failed)
    quit(1 if failed else 0)

func desktop() -> void:
    # Run the actual input / physics callbacks as well as the hand tests above.
    current_scene.get_node("Ground").rotation = Vector3.ZERO
    horse.global_transform = Transform3D(Basis.IDENTITY, Vector3.UP * .08)
    ride.player.global_transform = Transform3D(Basis(Vector3.UP, -PI / 2.), Vector3(-.8, .06, 0.))
    ride.set_physics_process(true)
    for n in 54:
        await physics_frame
    var mouse := InputEventMouseButton.new()
    mouse.button_index = MOUSE_BUTTON_LEFT
    mouse.pressed = true
    Input.parse_input_event(mouse)
    for n in 68:
        await physics_frame
    check(ride.state == Ride.State.RIDING, "Mouse reaches the saddle")
    var move := InputEventMouseMotion.new()
    move.relative = Vector2(160, -224)
    Input.parse_input_event(move)
    for n in 70:
        await physics_frame
    check(horse.speed > 2. and horse.turn_rate < -.42, "Mouse drag rides and steers right")
    mouse.pressed = false
    Input.parse_input_event(mouse)
    for n in 120:
        await physics_frame
    check(ride.state == Ride.State.WALKING, "Mouse release returns to walking")
