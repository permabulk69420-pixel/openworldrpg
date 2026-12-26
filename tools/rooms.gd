extends SceneTree
## Turns what tools/rooms.py wrote into world/rooms/<name>.scn: the room, what is solid in it, its light, and in its
## metadata where everything is. godot --headless --script tools/rooms.gd -- inn

const PACK := "res://tools/cache/pack/"
var raw: PackedByteArray
var arrays: Dictionary

func _initialize() -> void:
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://world/rooms"))
    for name_ in OS.get_cmdline_user_args():
        room(name_)
    print("PACKED")
    quit()

func bytes(key: String) -> PackedByteArray:
    return raw.slice(int(arrays[key][0]), int(arrays[key][0]) + int(arrays[key][1]))

func floats(key: String) -> PackedFloat32Array:
    return bytes(key).to_float32_array()

func vectors(key: String) -> PackedVector3Array:
    return bytes(key).to_vector3_array()

func picture(key: String, format: Image.Format) -> ImageTexture:
    return ImageTexture.create_from_image(Image.create_from_data(int(arrays[key][3]), int(arrays[key][2]), false, format, bytes(key)))

func at(p: Array) -> Vector3:
    return Vector3(p[0], p[1], p[2])

## What shines shows the room about it, as tools/around.gd has seen it.
func about(m: ShaderMaterial, name_: String, places: Dictionary) -> void:
    for when: String in ["day", "night"]:
        var f := "res://world/rooms/%s_%s.webp" % [name_, when]
        if ResourceLoader.exists(f):
            m.set_shader_parameter("around_" + when, load(f))
    if places.has("around"):
        m.set_shader_parameter("around_at", at(places.around[0]))
        m.set_shader_parameter("around_low", at(places.around[1]))
        m.set_shader_parameter("around_high", at(places.around[2]))

func room(name_: String) -> void:
    var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(PACK + "room_%s.json" % name_))
    raw = FileAccess.get_file_as_bytes(PACK + "room_%s.bin" % name_)
    arrays = info.arrays
    var places: Dictionary = info.places
    var root := Node3D.new()
    root.name = name_
    var body := StaticBody3D.new()
    body.name = "Body"
    root.add_child(body)
    body.owner = root
    for kit: String in info.kits:
        var a := []
        a.resize(Mesh.ARRAY_MAX)
        a[Mesh.ARRAY_VERTEX] = vectors(kit + "|pos")
        a[Mesh.ARRAY_NORMAL] = vectors(kit + "|normal")
        a[Mesh.ARRAY_TANGENT] = floats(kit + "|tangent")
        a[Mesh.ARRAY_TEX_UV] = bytes(kit + "|uv").to_vector2_array()
        a[Mesh.ARRAY_TEX_UV2] = bytes(kit + "|uv2").to_vector2_array()
        var c := PackedColorArray()
        var f := floats(kit + "|color")
        c.resize(f.size() / 4)
        for i in c.size():
            c[i] = Color(f[i * 4], f[i * 4 + 1], f[i * 4 + 2], f[i * 4 + 3])
        a[Mesh.ARRAY_COLOR] = c
        a[Mesh.ARRAY_INDEX] = bytes(kit + "|index").to_int32_array()
        var mesh := ArrayMesh.new()
        mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
        var m := ShaderMaterial.new()
        var better := kit.ends_with("_fine")
        var glass := kit.ends_with("_glass")
        m.shader = load("res://world/shaders/%s.gdshader" % ("glass" if glass else "inside_fine" if better else "inside"))
        m.set_shader_parameter("paint", load("res://art/fine_paint.webp" if better else "res://art/town_paint.webp"))
        m.set_shader_parameter("relief", load("res://art/fine_relief.jpg" if better else "res://art/town_relief.jpg"))
        if better or glass:
            about(m, name_, places)
        m.set_shader_parameter("light", picture(kit + "|light", Image.FORMAT_RGBA8))
        m.set_shader_parameter("dark", picture(kit + "|dark", Image.FORMAT_RGBA8))
        m.set_shader_parameter("lean", picture(kit + "|lean", Image.FORMAT_RGB8))
        # The lid of the chest moves about its own zero.
        var stands := Transform3D()
        if info.moves.has(kit):
            stands = Transform3D(Basis(Vector3.UP, info.moves[kit][1]), at(info.moves[kit][0]))
        m.set_shader_parameter("hearth", stands.affine_inverse() * (at(places.fire) + Vector3.UP * .16))
        mesh.surface_set_material(0, m)
        var node := MeshInstance3D.new()
        node.name = kit
        node.mesh = mesh
        node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        node.transform = stands
        root.add_child(node)
        node.owner = root
        if info.moves.has(kit):
            continue
        var shape := CollisionShape3D.new()
        shape.name = kit + "_solid"
        var faces := ConcavePolygonShape3D.new()
        faces.backface_collision = true
        faces.set_faces(vectors(kit + "|solid"))
        shape.shape = faces
        body.add_child(shape)
        shape.owner = root
    # Every flame in one draw.
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for half in 2:
        for q: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, -1), Vector2(1, 1), Vector2(-1, 1)]:
            st.set_uv(q)
            st.set_uv2(Vector2(half, 0))
            st.set_normal(Vector3.UP)
            st.add_vertex(Vector3(q.x * .09, q.y * .09, 0))
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_custom_data = true
    many.mesh = st.commit()
    many.instance_count = places.flames.size()
    # Written whole: without a screen Godot forgets instances that are set one by one.
    var b := PackedFloat32Array()
    var box := AABB(at(places.flames[0]), Vector3.ZERO)
    for f: Array in places.flames:
        b.append_array([1, 0, 0, f[0], 0, 1, 0, f[1], 0, 0, 1, f[2], 1, 1, 1, 1])
        box = box.expand(at(f))
    many.buffer = b
    var flames := MultiMeshInstance3D.new()
    flames.name = "Flames"
    flames.multimesh = many
    flames.custom_aabb = box.grow(.2)
    var wax := ShaderMaterial.new()
    wax.shader = load("res://world/shaders/candles.gdshader")
    flames.material_override = wax
    flames.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    root.add_child(flames)
    flames.owner = root
    root.set_meta("places", places)
    root.set_meta("air", floats("air"))
    root.set_meta("air_night", floats("air_night"))
    root.set_meta("air_size", Vector3i(int(arrays.air[4]), int(arrays.air[2]), int(arrays.air[3])))
    root.set_meta("air_at", Vector2(info.corner[0], info.corner[1]))
    root.set_meta("air_step", float(info.step))
    root.set_meta("air_heights", PackedFloat32Array(info.heights))
    root.set_script(load("res://world/room.gd"))
    var scene := PackedScene.new()
    scene.pack(root)
    ResourceSaver.save(scene, "res://world/rooms/%s.scn" % name_, ResourceSaver.FLAG_COMPRESS)
    root.free()
