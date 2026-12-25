extends StaticBody3D
## Ring of trees around a small part of the path. Only used in the practice scene.
var rng := RandomNumberGenerator.new()

func _ready() -> void:
    rng.seed = 71
    for i in 16:
        var boundary := CollisionShape3D.new()
        boundary.shape = BoxShape3D.new()
        boundary.shape.size = Vector3(3.9, 2.1, .2)
        var turn := Basis(Vector3.UP, TAU * i / 16.)
        boundary.transform = Transform3D(turn, turn.z * 8.5 + Vector3.UP)
        add_child(boundary)
    _ring(preload("res://world/kits/pine_a_LOD1.res"), 24, 9., 16., .8, 1.14)
    _ring(preload("res://world/kits/fir_b_LOD2.res"), 58, 12., 28., .7, 1.2)
    _ring(preload("res://world/kits/birch_LOD1.res"), 12, 9., 15., .65, 1.1)
    _ring(preload("res://world/kits/bush_b_LOD1.res"), 76, 8.5, 13., .8, 1.6)
    _ring(preload("res://world/kits/boulder_b_LOD1.res"), 23, 8.8, 12., .64, 1.2)
    _ring(preload("res://world/kits/fern_a_LOD1.res"), 141, 5.7, 9., .58, 1.1)
    _ring(preload("res://world/kits/grass_a_LOD1.res"), 520, 3., 9., .35, .91)
    _ring(preload("res://world/kits/clover_LOD1.res"), 126, 2.3, 7., .46, .83)
    _ring(preload("res://world/kits/stones_LOD1.res"), 42, 2.45, 7., .26, .51)

func _ring(mesh: Mesh, count: int, inner: float, outer: float, small: float, large: float) -> void:
    var batch := MultiMeshInstance3D.new()
    var group := MultiMesh.new()
    group.transform_format = MultiMesh.TRANSFORM_3D
    group.use_custom_data = true
    group.mesh = mesh
    group.instance_count = count
    for i in count:
        var angle := TAU * (i + rng.randf()) / count
        var p := Vector3(sin(angle), 0., cos(angle)) * rng.randf_range(inner, outer)
        var facing := Basis(Vector3.UP, rng.randf_range(0., TAU))
        var scale_ := rng.randf_range(small, large)
        if inner < 5. and absf(p.x) < 1.35:
            scale_ *= .24
        group.set_instance_transform(i, Transform3D(facing.scaled(Vector3.ONE * scale_), p))
        group.set_instance_custom_data(i, Color(-1494., -1473., -1473., -1473.))
    batch.multimesh = group
    batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(batch)
