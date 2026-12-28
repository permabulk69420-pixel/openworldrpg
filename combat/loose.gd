extends RigidBody3D
## Something let go of: it falls, knocks on what it lands on, and lies there until it is picked up or left behind.

const UNDER := 1 << 10 # a layer that only what falls knows

static var world: Node3D
var time := 0.
var noise: Node3D
var floor_: StaticBody3D # the ground right beneath it, with no underside that something thin could slip through to
var from_ := Vector3.INF # where that was last worked out

static func let_go(from: Node3D, boxes: Array, at: Transform3D, speed: Vector3, spin: Vector3, noise_: Node3D) -> RigidBody3D:
    var b := new()
    b.noise = noise_
    b.collision_layer = 0
    b.collision_mask = 1 | UNDER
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
    b._under()
    b.linear_velocity = speed.limit_length(9.)
    b.angular_velocity = spin.limit_length(14.)
    return b

func _landed(_what: Node) -> void:
    if linear_velocity.length() > .5:
        noise.play("drop", global_position, clampf(linear_velocity.length() * .3, .2, 1.))

func _process(delta: float) -> void:
    time += delta

func _physics_process(_delta: float) -> void:
    if not freeze and global_position.distance_squared_to(from_) > .0025:
        _under()

func _under() -> void:
    if not world:
        return
    from_ = global_position
    var high: float = world.height_at(from_.x, from_.z)
    if is_nan(high):
        return
    if not floor_:
        floor_ = StaticBody3D.new()
        floor_.collision_layer = UNDER
        floor_.collision_mask = 0
        floor_.top_level = true
        var shape := CollisionShape3D.new()
        shape.shape = WorldBoundaryShape3D.new()
        floor_.add_child(shape)
        add_child(floor_)
    var x := Vector3(.3, world.height_at(from_.x + .3, from_.z) - high, 0)
    var z := Vector3(0, world.height_at(from_.x, from_.z + .3) - high, .3)
    var up := z.cross(x).normalized()
    if not up.is_finite():
        up = Vector3.UP
    floor_.global_transform = Transform3D(Basis(Quaternion(Vector3.UP, up)), Vector3(from_.x, high, from_.z))

func forgotten(by: Vector3) -> bool:
    return time > 25. or global_position.distance_to(by) > 14.
