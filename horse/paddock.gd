extends StaticBody3D
## Isolated practice ground. The fence and trees reuse the game's existing kits.

const HALF := 45.

func _ready() -> void:
    var rails: Array[Transform3D] = []
    for side in 4:
        var turn := Basis(Vector3.UP, side * PI / 2.)
        var wall := CollisionShape3D.new()
        wall.shape = BoxShape3D.new()
        wall.shape.size = Vector3(HALF * 2., 1.45, .19)
        wall.transform = Transform3D(turn, turn * Vector3(0., .71, HALF))
        add_child(wall)
        for i in 30:
            rails.append(Transform3D(turn, turn * Vector3(-HALF + i * 3. + 1.5, 0., HALF)))
    _batch(preload("res://world/kits/fence_rail_LOD1.res"), rails)
    # A low green verge makes the rail easy to see at speed.
    var rng := RandomNumberGenerator.new()
    rng.seed = 49
    var verge: Array[Transform3D] = []
    for i in 550:
        var p := Vector3(rng.randf_range(-48., 48.), 0., rng.randf_range(-48., 48.))
        if maxf(absf(p.x), absf(p.z)) > HALF - 2.:
            var facing := Basis(Vector3.UP, rng.randf_range(0., TAU))
            verge.append(Transform3D(facing.scaled(Vector3.ONE * rng.randf_range(.4, .92)), p))
    _batch(preload("res://world/kits/grass_a_LOD1.res"), verge)
    var bushes: Array[Transform3D] = []
    for i in 175:
        var turn := Basis(Vector3.UP, TAU * i / 175.)
        bushes.append(Transform3D(turn.scaled(Vector3.ONE * 2.35), turn.z * rng.randf_range(65., 69.)))
    _batch(preload("res://world/kits/bush_b_LOD2.res"), bushes)
    # The two-triangle tree silhouettes are far outside the enclosure.
    var wood: Array[Transform3D] = []
    for i in 390:
        var angle := TAU * i / 390.
        var offset := Vector3(sin(angle), 0., cos(angle)) * rng.randf_range(73., 124.)
        wood.append(Transform3D(Basis(Vector3.UP, angle * 23.), offset))
    _batch(preload("res://world/kits/card.res"), wood, preload("res://world/materials/far_trees.res"))

func _batch(mesh: Mesh, items: Array[Transform3D], trees: ShaderMaterial = null) -> void:
    var batch := MultiMeshInstance3D.new()
    var group := MultiMesh.new()
    group.transform_format = MultiMesh.TRANSFORM_3D
    group.use_custom_data = true
    group.use_colors = trees != null
    group.mesh = mesh
    if trees:
        batch.material_override = trees
        batch.extra_cull_margin = 30.
    group.instance_count = items.size()
    for i in items.size():
        group.set_instance_transform(i, items[i])
        if trees:
            var row := i % 4
            var height := 15. + 5. * sin(i * .071) + 5. * sin(i * .89)
            group.set_instance_color(i, Color((row + .5) / 8., height / 32., .29, .41))
        # Dim the foot of each tree. Other kits get full sun and no lamps.
        var sunlight := Color(-2048., -2048., -2027., -2027.) if trees else Color(-1473., -1473., -1473., -1473.)
        group.set_instance_custom_data(i, sunlight)
    batch.multimesh = group
    batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(batch)
