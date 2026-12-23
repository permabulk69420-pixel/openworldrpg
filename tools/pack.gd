extends SceneTree
## Turns the models in kits/ and the chunks written by tools/build.py into scenes the game streams:
## world/near (full detail and collision), world/mid (simple land and far-off models) and
## world/far.scn (always there). godot --headless --script tools/pack.gd -- [kits|chunks]

const PACK := "res://tools/cache/pack/"
const PLANTS := ["fern_a", "fern_b", "bush_a", "grass_a", "grass_b", "clover"]
## How far away each level takes over from the one before, and where small things stop.
const LARGE := [28., 78., 165.]
const SMALL := [13., 32., 62.]
const LAND := [92., 215.]

var info: Dictionary
var shaders := {}
var raw: PackedByteArray
var arrays: Dictionary
var made := {}

func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    info = JSON.parse_string(FileAccess.get_file_as_string(PACK + "far.json"))
    for dir in ["kits", "materials", "near", "mid", "far"]:
        DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://world/" + dir))
    for n in ["ground", "land", "hills", "solid", "solid_far", "leaf", "far_tree", "water"]:
        shaders[n] = load("res://world/shaders/%s.gdshader" % n)
    var what := OS.get_cmdline_user_args()
    if what.is_empty() or "kits" in what:
        kits()
    if what.is_empty() or "chunks" in what:
        var size: int = info.core
        for z in range(-size, size):
            for x in range(-size, size):
                near(x, z)
                mid(x, z)
        far()
    print("PACKED")
    quit()

# --- models ----------------------------------------------------------------------------------

func material(kit: String, set_name: String, flat: bool, height: float, half: Vector2) -> ShaderMaterial:
    var path := "res://world/materials/%s_%s%s.res" % [kit, set_name, "_far" if flat else ""]
    if made.has(path):
        return made[path]
    var m := ShaderMaterial.new()
    var file := "res://art/%s_albedo" % set_name
    var leaf := set_name in ["needles", "plants"]
    m.shader = shaders.leaf if leaf else (shaders.solid_far if flat else shaders.solid)
    m.set_shader_parameter("albedo", load(file + (".png" if ResourceLoader.exists(file + ".png") else ".jpg")))
    if not leaf and not flat:
        m.set_shader_parameter("relief", load("res://art/%s_normal.jpg" % set_name))
    if kit in info.tall:
        m.set_shader_parameter("tall", height)
    else:
        m.set_shader_parameter("span", half)
    if kit in PLANTS:
        m.set_shader_parameter("give", {"grass_a": .13, "fern_a": .06, "fern_b": .04}.get(kit, .02))
        m.set_shader_parameter("thin", .75)
        m.set_shader_parameter("lie", .85 if kit in ["grass_a", "grass_b", "clover"] else .45)
        m.set_shader_parameter("tint", Vector3(.85, .98, .50) if kit.begins_with("grass") else Vector3(1.12, 1.05, .78))
    elif leaf:
        m.set_shader_parameter("tint", Vector3(.90, .86, .86))
        if kit.begins_with("sapling"):
            m.set_shader_parameter("give", .10)
    ResourceSaver.save(m, path)
    m.take_over_path(path)
    made[path] = m
    return m

func kits() -> void:
    var dir := ProjectSettings.globalize_path("res://kits/")
    for file in DirAccess.get_files_at(dir):
        if not file.ends_with(".glb"):
            continue
        var doc := GLTFDocument.new()
        var state := GLTFState.new()
        if doc.append_from_file(dir + file, state) != OK:
            push_error("Cannot read " + file)
            continue
        var scene := doc.generate_scene(state)
        var nodes := scene.find_children("*", "MeshInstance3D", true, false)
        var whole := AABB()
        for node: MeshInstance3D in nodes:
            if node.name.ends_with("_LOD0"):
                whole = node.mesh.get_aabb()
        var half := Vector2(maxf(-whole.position.x, whole.end.x), maxf(-whole.position.z, whole.end.z)) * .55
        for node: MeshInstance3D in nodes:
            var label := String(node.name)
            if label.ends_with("_COL"):
                continue
            var kit := label.substr(0, label.rfind("_"))
            var level := int(label.right(1))
            var mesh := ArrayMesh.new()
            for s in node.mesh.get_surface_count():
                var a := node.mesh.surface_get_arrays(s)
                var source := node.mesh.surface_get_material(s)
                var set_name := source.resource_name.get_slice(".", 0)
                var leaf := set_name in ["needles", "plants"]
                for i in [Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_BONES, Mesh.ARRAY_WEIGHTS]:
                    a[i] = null
                if not leaf and level == 0:
                    var st := SurfaceTool.new()
                    st.create_from_arrays(a)
                    st.generate_tangents()
                    a = st.commit_to_arrays()
                mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
                mesh.surface_set_material(mesh.get_surface_count() - 1, material(kit, set_name, level > 0, whole.end.y, half))
            ResourceSaver.save(mesh, "res://world/kits/%s_LOD%d.res" % [kit, level], ResourceSaver.FLAG_COMPRESS)
        scene.free()
    # A flat card for the far trees, one metre high and half as wide.
    var card := ArrayMesh.new()
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-.25, 0, 0), Vector3(.25, 0, 0), Vector3(.25, 1, 0), Vector3(-.25, 1, 0)])
    a[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)])
    a[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK, Vector3.BACK])
    a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
    card.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
    ResourceSaver.save(card, "res://world/kits/card.res")

func model(kit: String, level: int) -> Mesh:
    var path := "res://world/kits/%s_LOD%d.res" % [kit, level]
    return load(path) if ResourceLoader.exists(path) else null

# --- reading ---------------------------------------------------------------------------------

func open(file: String) -> Dictionary:
    var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(PACK + file + ".json"))
    raw = FileAccess.get_file_as_bytes(PACK + file + ".bin")
    arrays = d.arrays
    return d

func bytes(key: String) -> PackedByteArray:
    var at: Array = arrays[key]
    return raw.slice(int(at[0]), int(at[0] + at[1]))

func floats(key: String) -> PackedFloat32Array:
    return bytes(key).to_float32_array()

func vectors(key: String) -> PackedVector3Array:
    var f := floats(key)
    var out := PackedVector3Array()
    out.resize(f.size() / 3)
    for i in out.size():
        out[i] = Vector3(f[i * 3], f[i * 3 + 1], f[i * 3 + 2])
    return out

func surface(prefix: String, extra := {}) -> ArrayMesh:
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX] = vectors(prefix + "pos")
    if arrays.has(prefix + "normal"):
        a[Mesh.ARRAY_NORMAL] = vectors(prefix + "normal")
    a[Mesh.ARRAY_INDEX] = bytes(prefix + "index").to_int32_array()
    for i in extra:
        a[i] = extra[i]
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
    return mesh

# --- nodes -----------------------------------------------------------------------------------

func add(parent: Node, node: Node, label: String) -> Node:
    node.name = label
    parent.add_child(node)
    return node

func show(parent: Node, label: String, mesh: Mesh, paint: Material) -> MeshInstance3D:
    var node: MeshInstance3D = add(parent, MeshInstance3D.new(), label)
    node.mesh = mesh
    node.material_override = paint
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    return node

func many(parent: Node, label: String, mesh: Mesh, buffer: PackedFloat32Array, box: AABB, from := 0., to := 0.) -> MultiMeshInstance3D:
    var node: MultiMeshInstance3D = add(parent, MultiMeshInstance3D.new(), label)
    var mm := MultiMesh.new()
    mm.transform_format = MultiMesh.TRANSFORM_3D
    mm.use_colors = true
    mm.use_custom_data = true
    mm.mesh = mesh
    mm.instance_count = buffer.size() / 20
    mm.buffer = buffer
    node.multimesh = mm
    node.custom_aabb = box
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    node.visibility_range_begin = from
    node.visibility_range_begin_margin = minf(2., from * .05)
    node.visibility_range_end = to
    node.visibility_range_end_margin = minf(2., to * .05)
    return node

func save(root: Node, path: String) -> void:
    for node in root.find_children("*", "", true, false):
        node.owner = root
    var scene := PackedScene.new()
    scene.pack(root)
    ResourceSaver.save(scene, path, ResourceSaver.FLAG_COMPRESS)
    root.free()

## The height range of a chunk's land, with room for what stands on it.
func box_of(x: float, z: float, size: float, low: float, high: float) -> AABB:
    return AABB(Vector3(x, low - 1., z), Vector3(size, high - low + 29., size))

func reach(p: PackedVector3Array) -> Vector2:
    var out := Vector2(INF, -INF)
    for v in p:
        out = Vector2(minf(out.x, v.y), maxf(out.y, v.y))
    return out

func ground(light: Texture2D, layers: Texture2D) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    m.shader = shaders.ground
    m.set_shader_parameter("paint", load("res://art/ground_paint.png"))
    m.set_shader_parameter("relief", load("res://art/ground_relief.png"))
    m.set_shader_parameter("light", light)
    m.set_shader_parameter("layers", layers)
    return m

func picture(key: String, format: Image.Format) -> ImageTexture:
    var size := int(arrays[key][2])
    return ImageTexture.create_from_image(Image.create_from_data(size, size, false, format, bytes(key)))

## Things in 16 m squares, merged into bigger squares for the levels seen from further off.
func levels(root: Node, group: String, kit: String, squares: Dictionary, tall: Vector2, steps: Array, top: int) -> void:
    for level in range(top, 0, -1):
        # The last of the small levels comes in 32 m squares, like the middle one of the large.
        var wide := 2 if (group == "large" or level == 2) else 1
        for i in range(0, 4, wide):
            for j in range(0, 4, wide):
                var all := PackedFloat32Array()
                for a in wide:
                    for b in wide:
                        all.append_array(squares.get(Vector2i(i + a, j + b), PackedFloat32Array()))
                if all.is_empty():
                    continue
                var mesh := model(kit, level)
                if not mesh:
                    continue
                var last := level == top and group == "small"
                many(root, "%s_%s_%d_%d_%d" % [group, kit, level, i, j], mesh, all,
                    box_of(i * 16., j * 16., wide * 16., tall.x, tall.y), steps[level - 1], steps[level] if last else 0.)
    for at: Vector2i in squares:
        many(root, "%s_%s_0_%d_%d" % [group, kit, at.x, at.y], model(kit, 0), squares[at], box_of(at.x * 16., at.y * 16., 16., tall.x, tall.y))
    # Each level shows only while the next one up is still too close to.
    for node in root.get_children():
        var part := String(node.name).split("_")
        if not String(node.name).begins_with("%s_%s_" % [group, kit]):
            continue
        var level := int(part[-3])
        if level == top:
            continue
        var wide := 2 if (group == "large" or level + 1 == 2) else 1
        var up := "%s_%s_%d_%d_%d" % [group, kit, level + 1, int(part[-2]) / wide * wide, int(part[-1]) / wide * wide]
        if root.has_node(up):
            node.visibility_parent = node.get_path_to(root.get_node(up))

func near(x: int, z: int) -> void:
    var d := open("near_%d_%d" % [x, z])
    var root := Node3D.new()
    root.name = "near_%d_%d" % [x, z]
    root.position = Vector3(x, 0, z) * info.chunk
    var mesh := surface("")
    var tall := reach(mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX])
    var light := picture("light", Image.FORMAT_RG8)
    show(root, "Land", mesh, ground(light, picture("layers", Image.FORMAT_RGBA8)))
    # What the player's own hands are lit by.
    var small: Image = light.get_image().duplicate()
    small.resize(64, 64, Image.INTERPOLATE_BILINEAR)
    root.set_meta("light", small.get_data())
    var body: StaticBody3D = add(root, StaticBody3D.new(), "Body")
    var hills := CollisionShape3D.new()
    var map := HeightMapShape3D.new()
    var cells := int(d.cells)
    map.map_width = cells + 1
    map.map_depth = cells + 1
    var data := floats("heights")
    for i in data.size():
        data[i] /= d.grid
    map.map_data = data
    hills.shape = map
    hills.scale = Vector3.ONE * d.grid
    hills.position = Vector3(1, 0, 1) * info.chunk * .5
    add(body, hills, "Land")
    if arrays.has("solid"):
        var solid := CollisionShape3D.new()
        var faces := ConcavePolygonShape3D.new()
        faces.backface_collision = true
        faces.set_faces(vectors("solid"))
        solid.shape = faces
        add(body, solid, "Things")
    for group in ["large", "small"]:
        var kinds := {}
        for key: String in arrays:
            var part := key.split("|")
            if part[0] == group:
                kinds.get_or_add(part[1], {})[Vector2i(int(part[2]), int(part[3]))] = floats(key)
        for kit in kinds:
            levels(root, group, kit, kinds[kit], tall, LARGE if group == "large" else SMALL, 1 if group == "large" else 2)
    save(root, "res://world/near/%d_%d.scn" % [x, z])

func land_paint() -> ShaderMaterial:
    var path := "res://world/materials/land.res"
    if not made.has(path):
        var m := ShaderMaterial.new()
        m.shader = shaders.land
        m.set_shader_parameter("picture", load("res://world/far/land.png"))
        m.set_shader_parameter("light", load("res://world/far/light.png"))
        m.set_shader_parameter("across", info.chunk * info.core * 2.)
        ResourceSaver.save(m, path)
        m.take_over_path(path)
        made[path] = m
    return made[path]

func mid(x: int, z: int) -> void:
    open("mid_%d_%d" % [x, z])
    var root := Node3D.new()
    root.name = "mid_%d_%d" % [x, z]
    root.position = Vector3(x, 0, z) * info.chunk
    var mesh := surface("")
    var tall := reach(mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX])
    show(root, "Land", mesh, land_paint())
    for key: String in arrays:
        if key.begins_with("large|"):
            var kit := key.get_slice("|", 1)
            if model(kit, 2):
                many(root, "large_" + kit, model(kit, 2), floats(key), box_of(0, 0, info.chunk, tall.x, tall.y), 0., LARGE[2])
    save(root, "res://world/mid/%d_%d.scn" % [x, z])

func far_paint() -> ShaderMaterial:
    var path := "res://world/materials/far_tree.res"
    if not made.has(path):
        var m := ShaderMaterial.new()
        m.shader = shaders.far_tree
        m.set_shader_parameter("albedo", load("res://art/far_albedo.png"))
        m.set_shader_parameter("facing", load("res://art/far_normal.png"))
        ResourceSaver.save(m, path)
        m.take_over_path(path)
        made[path] = m
    return made[path]

func far() -> void:
    open("far")
    var root := Node3D.new()
    root.name = "Far"
    var card: Mesh = load("res://world/kits/card.res")
    for z in range(-int(info.core), int(info.core)):
        for x in range(-int(info.core), int(info.core)):
            var tile: Node3D = add(root, Node3D.new(), "tile_%d_%d" % [x, z])
            tile.position = Vector3(x, 0, z) * info.chunk
            var mesh := surface("tile|%d|%d|" % [x, z])
            var tall := reach(mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX])
            show(tile, "Land", mesh, land_paint())
            many(tile, "Trees", card, floats("trees|%d|%d" % [x, z]), box_of(0, 0, info.chunk, tall.x, tall.y)).material_override = far_paint()
    var colors := PackedColorArray()
    for s in floats("hills|sun"):
        colors.append(Color(s, s, s))
    var paint := ShaderMaterial.new()
    paint.shader = shaders.hills
    paint.set_shader_parameter("paint", load("res://art/ground_paint.png"))
    show(root, "Hills", surface("hills|", {Mesh.ARRAY_COLOR: colors}), paint)
    var woods: Node3D = add(root, Node3D.new(), "Woods")
    for key: String in arrays:
        if key.begins_with("hilltrees|"):
            var b := floats(key)
            var low := INF
            var high := -INF
            for i in range(7, b.size(), 20):
                low = minf(low, b[i])
                high = maxf(high, b[i])
            var part := key.split("|")
            many(woods, "%s_%s" % [part[1], part[2]], card, b,
                box_of(int(part[1]) * 256. - 1024., int(part[2]) * 256. - 1024., 256., low, high)).material_override = far_paint()
    var uv := PackedVector2Array()
    var f := floats("water|uv")
    for i in f.size() / 2:
        uv.append(Vector2(f[i * 2], f[i * 2 + 1]))
    colors = PackedColorArray()
    for s in floats("water|deep"):
        colors.append(Color(s * .5, 0, 0))
    paint = ShaderMaterial.new()
    paint.shader = shaders.water
    paint.set_shader_parameter("ripple", load("res://art/ripple.png"))
    paint.set_shader_parameter("light", load("res://world/far/light.png"))
    paint.set_shader_parameter("sky", load("res://world/far/sky.png"))
    paint.set_shader_parameter("across", info.chunk * info.core * 2.)
    show(root, "Stream", surface("water|", {Mesh.ARRAY_COLOR: colors, Mesh.ARRAY_TEX_UV: uv}), paint)
    # The middle of the stream, for its sound.
    var middle := PackedVector3Array()
    var strip := vectors("water|pos")
    for i in range(2, strip.size(), 20):
        middle.append(strip[i])
    root.set_meta("stream", middle)
    root.set_meta("core", int(info.core))
    root.set_meta("chunk", float(info.chunk))
    root.set_meta("start", Vector3(info.start[0], info.start[1], info.start[2]))
    save(root, "res://world/far/far.scn")
