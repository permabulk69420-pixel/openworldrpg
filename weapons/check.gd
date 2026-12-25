extends SceneTree
## Check render geometry and the grip transforms on the game's avatar.
const Held := preload("held.gd")
const Hands := preload("res://player/hands.gd")
const Blade := preload("res://combat/blade.gd")

var failures := 0
var checks := 0

func _initialize() -> void:
    _run.call_deferred()

func check(ok: bool, label: String) -> void:
    checks += 1
    if not ok:
        failures += 1
        push_error(label)

# Intersect the actual triangles with the plane of the grip centre. A long
# cylindrical grip can span the entire fist without any vertices halfway up.
func _fits(prop: Held) -> bool:
    var body: MeshInstance3D = prop.find_child("Body", true, false)
    var points := body.mesh.get_faces()
    var local := prop.grip.transform.affine_inverse()
    var hits := 0
    for i in range(0, points.size(), 3):
        for j in 3:
            var a := local * points[i + j]
            var b := local * points[i + (j + 1) % 3]
            if a.y >= 0. or b.y < 0.:
                continue
            var p := a.lerp(b, -a.y / (b.y - a.y))
            if p.length() < .04:
                hits += 1
                if absf(p.length() - .0178) > .0002:
                    return false
    return hits >= 32

func _run() -> void:
    var rig := Node3D.new()
    root.add_child(rig)
    for label in ["Left", "Right"]:
        var controller := XRController3D.new()
        controller.name = label
        rig.add_child(controller)
    var hands := Hands.new()
    rig.add_child(hands)
    hands.set_process(false)
    var sword: Held = preload("sword.tscn").instantiate()
    var shield: Held = preload("shield.tscn").instantiate()
    rig.add_child(sword)
    rig.add_child(shield)
    var steel: MeshInstance3D = sword.get_node("Arming/Body")
    var wood: MeshInstance3D = shield.get_node("Round/Body")
    var tip: Marker3D = sword.get_node("Tip")
    check(is_equal_approx(steel.get_aabb().end.y, Blade.TIP) and tip.position.is_equal_approx(Vector3.UP * Blade.TIP),
        "Blade end must match combat reach")
    var bounds := wood.get_aabb()
    check(Vector2(bounds.size.x, bounds.size.y).is_equal_approx(Vector2(.652, .652))
        and shield.grip.position.is_equal_approx(Vector3.BACK * .08), "Shield diameter and grip offset")
    check(steel.material_override is ShaderMaterial and steel.material_override == wood.material_override,
        "Both meshes need the shared weapon material")
    for prop: Held in [sword, shield]:
        check(_fits(prop), "%s mesh needs a 35.6 mm diameter at its grip" % prop.name)
        for side in 2:
            for angle in [0., .32, 1.16]:
                var hand := hands.hands[side]
                var pose := Transform3D(Basis.from_euler(Vector3(.64, -.58, angle)), Vector3(.3, 1.3, -.2))
                var forward := Basis(Vector3.RIGHT, -angle)
                prop.global_transform = prop.target(pose, forward)
                prop.fit_hand(hands, side)
                var fit: Dictionary = Held.GRIPS["left" if side == 0 else "right"].sword
                var palm: Transform3D = hand.global_transform * fit.lies
                check(palm.origin.distance_to(pose.origin) < .0001, "Grip centre drifted off the controller")
                check(palm.basis.x.dot(prop.grip.global_basis.x) > .9999, "Knuckles point away from the grip")
                check(palm.basis.y.dot(prop.grip.global_basis.y) > .9999, "Thumb points the wrong way")
                check(is_equal_approx(prop.global_basis.determinant(), 1.), "Singular grip basis")
                if prop.is_shield:
                    check(palm.basis.x.dot(-(pose.basis * forward).z) > .9999, "Shield must face the aim ray")
                else:
                    check(palm.basis.y.dot(prop.global_basis.y) > .9999, "Thumb must point toward the cross")
                var seated := true
                for j in hand.joints:
                    seated = seated and is_equal_approx(j.bend, fit.bends[j.key])
                check(seated, "Fingers not seated on first frame")
                prop.hide()
                prop.fit_hand(hands, side)
                check(hands.grasp[side].is_empty(), "Tracking loss must release the avatar grip")
                prop.show()
    rig.free()
    print("Weapon grips: %d checks, %d failures" % [checks, failures])
    quit(int(failures > 0))
