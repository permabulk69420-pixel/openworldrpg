extends RigidBody3D
## Something let go of: it falls, knocks on what it lands on, and lies there until it is picked up or left behind.

var time := 0.
var noise: Node3D

static func let_go(from: Node3D, boxes: Array, at: Transform3D, speed: Vector3, spin: Vector3, noise_: Node3D) -> RigidBody3D:
    var b := new()
    b.noise = noise_
    b.collision_layer = 0
    b.collision_mask = 1
    b.mass = 1.2
    b.continuous_cd = true
    for part: Array in boxes:
        var shape := CollisionShape3D.new()
        if part[0] is float:
            var ball := SphereShape3D.new()
            ball.radius = part[0]
            shape.shape = ball
        else:
            var box := BoxShape3D.new()
            box.size = part[0]
            shape.shape = box
        shape.position = part[1]
        b.add_child(shape)
    b.contact_monitor = true
    b.max_contacts_reported = 2
    b.body_entered.connect(b._landed)
    from.add_child(b)
    b.global_transform = at
    b.linear_velocity = speed.limit_length(9.)
    b.angular_velocity = spin.limit_length(14.)
    return b

func _landed(_what: Node) -> void:
    if linear_velocity.length() > .5:
        noise.play("drop", global_position, clampf(linear_velocity.length() * .3, .2, 1.))

func _process(delta: float) -> void:
    time += delta

func forgotten(by: Vector3) -> bool:
    return time > 25. or global_position.distance_to(by) > 14.
