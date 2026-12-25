extends SceneTree
## Run with --headless --xr-mode off --fixed-fps 72 --script wolf/check.gd
const Encounter := preload("res://wolf/test.tscn")
const Wolf := preload("res://wolf/wolf.gd")
var failures := 0
var checks := 0
var demo: Node3D
var wolf: Wolf
var hits := 0
var guards := 0
var misses := 0
var kills := 0

func _initialize() -> void:
    _run.call_deferred()

func check(ok: bool, label: String) -> void:
    checks += 1
    if not ok:
        failures += 1
        push_error(label)
    else:
        print("OK  ", label)

func _start() -> void:
    if demo:
        demo.free()
    demo = Encounter.instantiate()
    root.add_child(demo)
    demo.set_physics_process(false)
    wolf = demo.wolf
    hits = 0
    guards = 0
    misses = 0
    kills = 0
    wolf.bitten.connect(func(): hits += 1)
    wolf.blocked.connect(func(): guards += 1)
    wolf.missed.connect(func(): misses += 1)
    wolf.defeated.connect(func(): kills += 1)

func _wait_for(state: int, seconds := 4.) -> void:
    for i in ceili(seconds * Engine.physics_ticks_per_second):
        if wolf.state == state:
            return
        await physics_frame
    check(false, "Timed out waiting for state %d, got %d" % [state, wolf.state])

func _tick(seconds: float) -> void:
    for i in ceili(seconds * Engine.physics_ticks_per_second):
        await physics_frame

func _swing() -> void:
    var click := InputEventMouseButton.new()
    click.button_index = MOUSE_BUTTON_LEFT
    click.pressed = true
    demo._input(click)
    await _tick(.78)

func _tracked_hands() -> void:
    var trackers: Array[XRControllerTracker] = []
    for hand in [&"left_hand", &"right_hand"]:
        var tracker := XRControllerTracker.new()
        tracker.name = hand
        tracker.type = XRServer.TRACKER_CONTROLLER
        trackers.append(tracker)
        XRServer.add_tracker(tracker)
    _start()
    demo.player.immersive = true
    demo.set_physics_process(true)
    for i in Engine.physics_ticks_per_second * 5:
        for tracker in trackers:
            var x := -.055 if tracker.name == &"left_hand" else .42
            var pose := Transform3D(Basis.IDENTITY, Vector3(x, .99, -.41))
            for key in [&"aim", &"grip"]:
                tracker.set_pose(key, pose, Vector3.ZERO, Vector3.ZERO, XRPose.XR_TRACKING_CONFIDENCE_HIGH)
        await physics_frame
    check(guards == 1 and hits == 0, "Simulated left controller can physically block a pounce")
    check(demo.sword.visible and demo.sword.global_position.is_equal_approx(demo.player.right.global_position),
        "Sword grip follows the tracked right hand")
    for tracker in trackers:
        tracker.invalidate_pose(&"grip")
    await _tick(.12)
    check(not demo.shield.visible and not demo.sword.visible, "Lost controller tracking removes both weapons")
    for tracker in trackers:
        XRServer.remove_tracker(tracker)

func _check_model() -> void:
    var rig := wolf.skeleton
    var fur: MeshInstance3D = rig.get_node("Guard")
    var body: MeshInstance3D = rig.get_node("Pelt")
    check(fur.skin != null and body.skin != null and fur.skeleton == body.skeleton,
        "Guard hairs and solid mesh follow the same skeleton")
    var coat: Texture2D = wolf.pelt.get_shader_parameter("coat")
    var mask: Texture2D = wolf.guard.get_shader_parameter("fibers")
    check(coat.get_width() == 2048 and mask.get_width() == 512 and mask.get_image().detect_alpha() == Image.ALPHA_BLEND,
        "Both coat textures loaded with the cutout alpha channel")
    check(fur.visibility_range_end > wolf.notice_distance and fur.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,
        "Extra fur is limited to nearby encounters and skips the shadow pass")
    var left := rig.find_bone("LidL")
    var right := rig.find_bone("LidR")
    var open := rig.get_bone_pose_position(left).y
    wolf.clips.seek(1.50, true)
    check(open - rig.get_bone_pose_position(left).y > .012 and open - rig.get_bone_pose_position(right).y > .012,
        "Both eyelids close during the idle blink")
    wolf.clips.seek(0., true)

func _run() -> void:
    _start()
    _check_model()
    await _wait_for(Wolf.CROUCH)
    check(wolf.voice.stream == Wolf.GROWL, "Crouch cues the growl")
    await _tick(.74)
    check(wolf.state == Wolf.CROUCH and hits == 0, "Player gets a warning before contact")
    await _wait_for(Wolf.RECOVER)
    await _tick(1.2)
    check(hits == 1 and guards + misses == 0 and demo.bites == 1, "One bite per undefended leap")
    check(wolf.state == Wolf.RECOVER, "Opening after landing")
    await _wait_for(Wolf.CROUCH)
    var lane := wolf.direction
    await _wait_for(Wolf.LEAP)
    demo.player.position.x += .56
    await _wait_for(Wolf.RECOVER)
    check(misses == 1 and hits == 1 and lane == wolf.direction, "Late sidestep escapes the committed lane")
    await _tick(.36)
    check(wolf.hp == 2, "Carrying a stationary sword does no damage")

    for kind in ["low", "sideways", "hidden"]:
        _start()
        demo._desktop(1., 1.)
        match kind:
            "low": demo.shield.position.y = .28
            "sideways": demo.shield.rotate_y(PI*.5)
            "hidden": demo.shield.hide()
        await _wait_for(Wolf.RECOVER, 5.)
        check(hits == 1 and guards == 0, "A %s shield leaves the player exposed" % kind)

    _start()
    await _wait_for(Wolf.CROUCH)
    var wall := StaticBody3D.new()
    var shape := CollisionShape3D.new()
    shape.shape = BoxShape3D.new()
    shape.shape.size = Vector3(2., 2., .1)
    wall.position = Vector3(0., 1., 1.66)
    wall.add_child(shape)
    demo.add_child(wall)
    await _wait_for(Wolf.RECOVER)
    check(misses == 1 and hits == 0 and wolf.position.z < wall.position.z, "An intervening wall stops the leap")

    _start()
    demo._desktop(1., 1.)
    await _wait_for(Wolf.PARRY, 5.)
    check(guards == 1 and hits + misses == 0, "A raised shield intercepts the jaw")
    await _tick(1.55)
    check(wolf.state == Wolf.PARRY and hits == 0, "A block buys extra counter time")
    demo.set_physics_process(true)
    await _swing()
    check(wolf.hp == 1 and kills == 0, "One desktop slash causes one wound")
    await _swing()
    check(kills == 1 and wolf.state == Wolf.DOWN and not wolf.settled, "Second slash ends the fight")
    await _swing()
    check(kills == 1 and hits == 0 and not wolf.is_physics_processing(), "No repeat rewards or bites after defeat")
    await _tick(4.)
    check(demo.wolf != wolf and demo.wolf.hp == 2, "Practice resets after victory")

    _start()
    # Drive the actual game blade and state without starting the town or loading its world.
    var combat := preload("res://combat/combat.gd").new()
    combat.add_child(combat.noise)
    wolf.sword = null
    wolf.combat = combat
    await _wait_for(Wolf.CROUCH)
    combat.still = true
    var held_time := wolf.elapsed
    await _tick(.32)
    check(held_time == wolf.elapsed, "Opening the book pauses the encounter")
    combat.still = false
    await _wait_for(Wolf.RECOVER)
    check(combat.hurt == 1., "Bite reaches the existing combat flash")
    combat.state = combat.HELD
    var rate := float(Engine.physics_ticks_per_second)
    for i in ceili(rate * .4):
        var pose := Transform3D(Basis(Vector3.RIGHT, -2.), Vector3(-1.+i*5./rate, 1., 2.5))
        combat.sword.place(pose)
        await physics_frame
    check(wolf.hp == 2, "Translation alone cannot score a cut")
    for i in ceili(rate * .4):
        demo._desktop(0., i/rate)
        combat.sword.place(demo.sword.global_transform)
        await physics_frame
    check(wolf.hp == 1, "A held sword from combat.gd can wound the wolf")
    wolf.combat = null
    combat.free()

    _start()
    demo._desktop(1., 1.)
    await _wait_for(Wolf.PARRY, 5.)
    await _tick(.35)
    demo.player.head.rotation.x = -.63
    # 24 rendered positions per second with several physics steps between them.
    for i in ceili(rate * .64):
        var sample := floorf(24. * i / rate) / 24.
        demo._desktop(0., sample)
        await physics_frame
    check(wolf.hp == 1, "Repeated samples between rendered frames preserve the swing")

    _start()
    await _tick(.45)
    var parts := wolf.body()
    var valid := wolf in get_nodes_in_group(&"beast") and wolf.settled and wolf.solid.get_rid().is_valid()
    for part: Array in parts:
        valid = valid and wolf.skeleton.find_bone(part[4]) >= 0 and part[1].distance_to(part[2]) > .1
    check(valid, "Bow can find animated capsules, collider and attachment bones")
    check(not wolf.shot(parts[2], parts[2][1], Vector3.FORWARD, 26.) and wolf.hp == 1, "Body arrow wounds")
    check(wolf.shot(parts[0], parts[0][1], Vector3.FORWARD, 23.) and kills == 1, "Arrow finishes a wounded wolf")
    _start()
    await _tick(.35)
    var head: Array = wolf.body()[0]
    check(wolf.shot(head, head[1], Vector3.FORWARD, 28.) and kills == 1, "Clean fast headshot is lethal")
    _start()
    demo.set_physics_process(true)
    await _tick(16.)
    check(demo.bites == 0 and demo.wolf != wolf and hits == 3, "Three bites restart practice")
    await _tracked_hands()
    demo.free()
    await process_frame
    print("Wolf encounter: %d checks, %d failures" % [checks, failures])
    quit(int(failures != 0))
