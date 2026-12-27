extends SceneTree
## Turns the models in kits/ and the chunks written by tools/build.py into scenes the game streams:
## world/near (full detail and collision), world/mid (simple land and far-off models) and
## world/far.scn (always there). godot --headless --script tools/pack.gd -- [kits|chunks|far]

const PACK := "res://tools/cache/pack/"
const PLANTS := ["fern_a", "fern_b", "bush_a", "grass_a", "grass_b", "turf", "clover", "meadow", "flowers_a", "flowers_b", "wheat", "nettles", "reeds", "cabbage", "herbs"]
const LEAFY := ["needles", "plants", "leaves", "blades"]
const TOWN := ["lime", "daub", "beam", "boards", "rubble", "ashlar", "thatch", "shingle", "tile", "straw", "plank", "iron", "linen", "painted", "leather", "coal",
    "floor", "smoke", "wool", "pot", "pewter", "food", "wax", "flag"]
const Growth := preload("res://world/growth.gd")
## In which order things are drawn, whatever their distance. What is solid hides leaves, and those hide the ground, which costs
## the most to paint. Leaves have 0 to 5 by how far off they are meant for.
const SOLID := -10
const TOWNS := -5
const GROUND := 6
const PICTURES := 8
const LAND_FAR := 10
const WATER := 12
## Trees one cannot see through, and how far out the dark heart of the crown reaches at each level: the share of the leaves
## that is nearer to the stem. It hides whatever stands behind it, which else would all be drawn. Close by one sees between
## the branches of a fir, and it would look like another tree inside the tree: none there.
const HEARTS := {"linden": [.12, .22, .36], "oak": [.12, .22, .36], "willow": [.12, .22, .36], "hedge": [.5, .5, .5]}
## Where the trees of a thicket stand (tools/trees.py): each has a heart of its own.
const STANDS := {"thicket": [Vector2(0, 0), Vector2(1.45, .75), Vector2(-1.25, 1.), Vector2(.15, -1.5)]}
const ROCK := 5

var info: Dictionary
var shaders := {}
var raw: PackedByteArray
var arrays: Dictionary
var made := {}
var region: Vector4
var fences: Array
var corner := Vector2.ZERO # of the chunk that is being packed

func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    info = JSON.parse_string(FileAccess.get_file_as_string(PACK + "far.json"))
    for dir in ["kits", "materials", "near", "mid", "far"]:
        DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://world/" + dir))
    for n in ["ground", "ground_town", "land", "hills", "solid", "solid_far", "leaf", "leaf_mid", "leaf_far", "blades", "blades_mid", "blades_far", "far_tree", "water", "lake", "smoke", "motes", "birds", "town", "town_flat", "fence", "fence_flat"]:
        shaders[n] = load("res://world/shaders/%s.gdshader" % n)
    region = Vector4(info.cx[0], info.cz[0], info.cx[1] - info.cx[0], info.cz[1] - info.cz[0]) * info.chunk
    fences = JSON.parse_string(FileAccess.get_file_as_string(PACK + "fences.json")).fences
    var what := OS.get_cmdline_user_args()
    if what.is_empty() or "kits" in what:
        kits()
        repeated()
    if what.is_empty() or "chunks" in what:
        for at: Array in info.doing:
            near(int(at[0]), int(at[1]))
            mid(int(at[0]), int(at[1]))
        far()
    elif "far" in what:
        far()
    if "lists" in what:
        # The scenes as they are, with only what grows on them read again.
        for z in range(int(info.cz[0]), int(info.cz[1])):
            for x in range(int(info.cx[0]), int(info.cx[1])):
                open("near_%d_%d" % [x, z])
                corner = Vector2(x, z) * info.chunk
                for level in ["near", "mid"]:
                    var path := "res://world/%s/%d_%d.scn" % [level, x, z]
                    var root: Node3D = load(path).instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
                    root.scene_file_path = ""
                    for node in root.get_children():
                        if node is MultiMeshInstance3D:
                            root.remove_child(node)
                            node.free()
                        elif String(node.name).begins_with("Town"):
                            node.material_override.render_priority = TOWNS
                        elif node.name == &"Land" and level == "near":
                            node.material_override.render_priority = GROUND
                    root.set_meta("grows", lists("small" if level == "near" else "large"))
                    save(root, path)
    print("PACKED")
    quit()

# --- models ----------------------------------------------------------------------------------

func material(kit: String, set_name: String, level: int, height: float, half: Vector2, solid := false) -> ShaderMaterial:
    var flat := level > 0
    var leaf := set_name in LEAFY and not solid
    var path := "res://world/materials/%s_%s%s.res" % [kit, set_name, "_heart" if solid else ["", "_mid", "_far"][level]]
    if made.has(path):
        return made[path]
    var m := ShaderMaterial.new()
    var file := "res://art/%s_albedo" % set_name
    m.shader = shaders[("blades" if set_name == "blades" else "leaf") + ["", "_mid", "_far"][level]] if leaf else (shaders.solid_far if flat else shaders.solid)
    m.render_priority = level * 2 if leaf else SOLID
    if set_name != "blades":
        m.set_shader_parameter("albedo", load(file + (".png" if ResourceLoader.exists(file + ".png") else ".jpg")))
    if not leaf and not flat:
        m.set_shader_parameter("relief", load("res://art/%s_normal.jpg" % set_name))
    if kit in info.tall:
        m.set_shader_parameter("tall", height)
    else:
        m.set_shader_parameter("span", half)
    if kit in PLANTS:
        m.set_shader_parameter("give", {"grass_a": .13, "fern_a": .06, "fern_b": .04, "meadow": .16, "wheat": .15, "flowers_a": .10, "flowers_b": .10, "reeds": .12, "nettles": .06}.get(kit, .02))
        m.set_shader_parameter("thin", .75)
        m.set_shader_parameter("lie", .85 if kit in ["grass_a", "grass_b", "turf", "clover", "meadow", "flowers_a", "flowers_b", "wheat"] else .45)
        if set_name == "blades":
            m.set_shader_parameter("give", {"grass_a": .10, "grass_b": .05, "turf": .02, "meadow": .15}[kit])
            var ends: Array = Growth.SPECIAL[kit]
            m.set_shader_parameter("swap", Vector3(ends[level] if level < 2 else 0., 0. if level == 0 else ends[level - 1] + Growth.SQUARE * 1.5 + 2., 0.))
        elif set_name == "plants":
            m.set_shader_parameter("tint", Vector3(1.12, 1.05, .78))
        elif kit in ["reeds"]:
            m.set_shader_parameter("tint", Vector3(.62, .62, .50))
        elif kit in ["herbs", "nettles", "cabbage"]:
            m.set_shader_parameter("tint", Vector3(.80, .72, .60))
        elif kit == "wheat":
            m.set_shader_parameter("tint", Vector3(.85, .80, .72))
    elif set_name == "leaves":
        m.set_shader_parameter("tint", {"linden": Vector3(.92, .92, .80), "oak": Vector3(.92, .90, .78)}.get(kit, Vector3(.74, .75, .62)))
        m.set_shader_parameter("give", {"willow": .34, "birch": .26, "hedge": .05, "bush_b": .07}.get(kit, .2))
    elif leaf:
        m.set_shader_parameter("tint", Vector3(.90, .86, .86))
        if kit.begins_with("sapling"):
            m.set_shader_parameter("give", .10)
    if solid_or_tree(kit):
        var ends := Growth.reaches(kit, false)
        var here := ends[mini(level, ends.size() - 1)] as float
        var last := not ResourceLoader.exists("res://world/kits/%s_LOD%d.res" % [kit, level + 1]) and level > 0
        # The last level of a tree goes while its picture comes, and that of anything else sinks into the ground.
        var how := 0. if not last else (1. if kit in Growth.BIG or kit in Growth.BROAD else 2.)
        if last:
            here = ends[-1] if how == 1. or ends.size() < 4 else ends[2]
        m.set_shader_parameter("swap", Vector3(here, ends[2] if how == 1. else (ends[level - 1] * 1.12 + 5. if level else 0.), how))
    if kit in Growth.THINS:
        m.set_shader_parameter("fewer", Growth.SPECIAL.get(kit, Growth.SMALL)[-1])
    ResourceSaver.save(m, path)
    m.take_over_path(path)
    made[path] = m
    return m

## What growth.gd counts as large. Plants see to themselves.
func solid_or_tree(kit: String) -> bool:
    return kit not in PLANTS and (kit in Growth.LIMITS or kit in Growth.BIG or kit in Growth.BROAD or kit == "apple")

func kits() -> void:
    var dir := ProjectSettings.globalize_path("res://kits/")
    for file in DirAccess.get_files_at(dir):
        if not file.ends_with(".glb") or file.ends_with("_fine.glb") or file.ends_with("_glass.glb"): # those are in the rooms
            continue
        var doc := GLTFDocument.new()
        var state := GLTFState.new()
        if doc.append_from_file(dir + file, state) != OK:
            push_error("Cannot read " + file)
            continue
        if state.materials.any(func(m: Material): return m.resource_name.get_slice(".", 0) in TOWN):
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
                var leaf := set_name in LEAFY
                var way := ways(a)
                for i in [Mesh.ARRAY_CUSTOM0, Mesh.ARRAY_TANGENT, Mesh.ARRAY_TEX_UV2, Mesh.ARRAY_BONES, Mesh.ARRAY_WEIGHTS]:
                    a[i] = null
                if not leaf and level == 0:
                    var st := SurfaceTool.new()
                    st.create_from_arrays(a)
                    st.generate_tangents()
                    a = st.commit_to_arrays()
                var solid := []
                var format := Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES if leaf else 0
                if way:
                    assert(way.size() == a[Mesh.ARRAY_VERTEX].size() * 8)
                    a[Mesh.ARRAY_CUSTOM0] = way
                    format |= Mesh.ARRAY_CUSTOM_RGBA_HALF << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
                mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, format)
                a[Mesh.ARRAY_CUSTOM0] = null
                mesh.surface_set_material(mesh.get_surface_count() - 1, material(kit, set_name, level, whole.end.y, half))
                if leaf and HEARTS.has(kit) and HEARTS[kit][level] > 0.:
                    for one: Array in stand(a, STANDS.get(kit, [])):
                        solid = both(solid, heart(one, HEARTS[kit][level], kit == "hedge", kit.begins_with("fir") or kit == "thicket", kit == "thicket"))
                if solid:
                    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, solid)
                    mesh.surface_set_material(mesh.get_surface_count() - 1, material(kit, set_name, 1, whole.end.y, half, true))
            ResourceSaver.save(mesh, "res://world/kits/%s_LOD%d.res" % [kit, level], ResourceSaver.FLAG_COMPRESS)
        scene.free()
    # A flat card for the far trees, one metre high and half as wide. It has five pairs of corners, from the foot up, and the
    # shader puts them where the outline of the tree is. UV says which corner it is.
    var card := ArrayMesh.new()
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    var corners := PackedVector3Array()
    var which := PackedVector2Array()
    var order := PackedInt32Array()
    for i in 5:
        for side in 2:
            corners.append(Vector3(side * .5 - .25, i / 4., 0))
            which.append(Vector2(side, i / 4.))
        if i:
            order.append_array([i * 2 - 2, i * 2 - 1, i * 2 + 1, i * 2 - 2, i * 2 + 1, i * 2])
    a[Mesh.ARRAY_VERTEX] = corners
    a[Mesh.ARRAY_TEX_UV] = which
    a[Mesh.ARRAY_INDEX] = order
    card.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
    ResourceSaver.save(card, "res://world/kits/card.res")

## How far each corner has to go to where the next level has it: tools/trees.py puts it in two more sets of coordinates.
func ways(a: Array) -> PackedByteArray:
    var out := PackedByteArray()
    if a[Mesh.ARRAY_TEX_UV2] == null or a[Mesh.ARRAY_CUSTOM0] == null:
        return out
    var xy: PackedVector2Array = a[Mesh.ARRAY_TEX_UV2]
    var z: PackedFloat32Array = a[Mesh.ARRAY_CUSTOM0]
    var wide := z.size() / xy.size()
    out.resize(xy.size() * 8)
    for i in xy.size():
        out.encode_half(i * 8, xy[i].x)
        out.encode_half(i * 8 + 2, xy[i].y)
        out.encode_half(i * 8 + 4, z[i * wide])
    return out

## Those triangles alone, without the corners that nobody needs any more.
func only(a: Array, index: PackedInt32Array) -> Array:
    var new := {}
    for k in index:
        if not new.has(k):
            new[k] = new.size()
    var out := a.duplicate()
    for i in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV]:
        if a[i] == null:
            continue
        var to: Variant = a[i].duplicate()
        to.resize(new.size())
        for k: int in new:
            to[new[k]] = a[i][k]
        out[i] = to
    out[Mesh.ARRAY_INDEX] = PackedInt32Array(Array(index).map(func(k: int) -> int: return new[k]))
    return out

func both(a: Array, b: Array) -> Array:
    if a.is_empty() or b.is_empty():
        return b if a.is_empty() else a
    var out := []
    out.resize(Mesh.ARRAY_MAX)
    for i in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV]:
        out[i] = a[i] + b[i]
    var index: PackedInt32Array = a[Mesh.ARRAY_INDEX].duplicate()
    for k: int in b[Mesh.ARRAY_INDEX]:
        index.append(k + a[Mesh.ARRAY_VERTEX].size())
    out[Mesh.ARRAY_INDEX] = index
    return out

## The leaves of several trees, by which of them each triangle is nearest to.
func stand(a: Array, feet: Array) -> Array:
    if feet.is_empty():
        return [a]
    var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
    var index: PackedInt32Array = a[Mesh.ARRAY_INDEX]
    var whose := feet.map(func(_f: Vector2) -> Array: return [])
    for i in range(0, index.size(), 3):
        var p := (v[index[i]] + v[index[i + 1]] + v[index[i + 2]]) / 3.
        var best := 0
        for k in feet.size():
            if feet[k].distance_squared_to(Vector2(p.x, p.z)) < feet[best].distance_squared_to(Vector2(p.x, p.z)):
                best = k
        whose[best].append_array([index[i], index[i + 1], index[i + 2]])
    return whose.map(func(three: Array) -> Array: return only(a, PackedInt32Array(three)))

## A closed, dark shape inside a crown: a few rings, each round the middle of the leaves at its height.
func heart(leaves: Array, share: float, square: bool, skirts := false, plain := false) -> Array:
    var RINGS := 4 if plain else 6
    var SIDES := 4 if plain else 7
    var v: PackedVector3Array = leaves[Mesh.ARRAY_VERTEX]
    var index: PackedInt32Array = leaves[Mesh.ARRAY_INDEX]
    var parts := []
    var sum := 0.
    for i in range(0, index.size(), 3):
        var p := v[index[i]]
        var q := v[index[i + 1]]
        var r := v[index[i + 2]]
        var area := (q - p).cross(r - p).length()
        parts.append([(p + q + r) / 3., area])
        sum += area
    parts.sort_custom(func(m: Array, n: Array): return m[0].y < n[0].y)
    var low := INF
    var high := 0.
    var so_far := 0.
    for part: Array in parts:
        so_far += part[1]
        if so_far > sum * .12:
            low = minf(low, part[0].y)
        if so_far < sum * .95:
            high = part[0].y
    # What it is painted with: the thick of the first card.
    var uv: PackedVector2Array = leaves[Mesh.ARRAY_TEX_UV]
    var card := Rect2(uv[index[0]], Vector2.ZERO)
    for i in 6:
        card = card.expand(uv[index[i]])
    card = card.grow_individual(-card.size.x * .28, -card.size.y * .30, -card.size.x * .28, -card.size.y * .15)
    var points := PackedVector3Array()
    var luck := RandomNumberGenerator.new()
    luck.seed = 5
    if square:
        var box := AABB(v[0], Vector3.ZERO)
        for p in v:
            box = box.expand(p)
        var half := box.size * Vector3(.49, .40, .5 * share)
        for y: float in [box.position.y + .05, box.position.y + half.y * 2.]:
            for corner: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(-1, -1), Vector2(1, -1)]:
                points.append(Vector3(box.get_center().x + corner.x * half.x, y, box.get_center().z + corner.y * half.z))
        return closed(points, 2, 4, card)
    for i in RINGS:
        var y := lerpf(low, high, i / float(RINGS - 1))
        var tall := (high - low) / (RINGS - 1) * .6
        var near := parts.filter(func(part: Array): return absf(part[0].y - y) < tall)
        var middle := Vector2.ZERO
        var weight := 0.
        for part: Array in near:
            middle += Vector2(part[0].x, part[0].z) * part[1]
            weight += part[1]
        middle /= maxf(weight, .0001)
        var out := near.map(func(part: Array): return [Vector2(part[0].x, part[0].z).distance_to(middle), part[1]])
        out.sort_custom(func(m: Array, n: Array): return m[0] < n[0])
        var reach := .05
        var passed := 0.
        for o: Array in out:
            passed += o[1]
            reach = o[0]
            if passed > weight * share:
                break
        if skirts:
            # Under each other like the branches of a fir: narrow above, and with a torn hem that hangs a little.
            if i == RINGS - 1:
                break
            var step := (high - low) / (RINGS - 1)
            var phase := luck.randf() * TAU
            for k in SIDES * 2:
                var turn := phase + k * PI / SIDES
                var tip := k % 2 == 0
                var r := reach * (luck.randf_range(1.0, 1.2) if tip else luck.randf_range(.70, .86)) * (.80 if i == 0 else 1.)
                points.append(Vector3(middle.x + cos(turn) * r, y - step * (luck.randf_range(.16, .34) if tip else -.10), middle.y + sin(turn) * r))
            # The last one comes to a point.
            var above := reach * (.05 if i == RINGS - 2 else .40)
            for k in SIDES * 2:
                var turn := phase + k * PI / SIDES
                points.append(Vector3(middle.x + cos(turn) * above, y + step * 1.12, middle.y + sin(turn) * above))
            continue
        for k in SIDES:
            var turn := (k + i * .5) * TAU / SIDES
            var r := reach * luck.randf_range(.70, 1.22) * (.3 if i == 0 else (.55 if i == RINGS - 1 else 1.))
            points.append(Vector3(middle.x + cos(turn) * r, y, middle.y + sin(turn) * r))
    if skirts:
        return tiers(points, SIDES * 2, card, .34 if plain else .55)
    return closed(points, RINGS, SIDES, card)

## Pairs of rings, a hem and what it hangs from. The hems get more light.
func tiers(points: PackedVector3Array, sides: int, card: Rect2, bright: float) -> Array:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in points.size():
        var hem := i / sides % 2 == 0
        var k := i % sides
        var middle := Vector3.ZERO
        for j in sides:
            middle += points[i - k + j] / sides
        st.set_color(Color((.26 if hem and k % 2 == 0 else (.21 if hem else .15)) * bright, 0, fposmod(i / sides * .37, 1.), 1))
        st.set_uv(card.position + card.size * Vector2(pingpong(k * .5, 1.), 0. if hem else 1.))
        st.set_normal(((points[i] - middle) * Vector3(1, 0, 1)).normalized() * .8 + Vector3.UP * .6)
        st.add_vertex(points[i])
    for t in points.size() / sides / 2:
        for k in sides:
            var a := t * 2 * sides + k
            var b := t * 2 * sides + (k + 1) % sides
            for corner: int in [a, b, a + sides, b, b + sides, a + sides]:
                st.add_index(corner)
    return st.commit_to_arrays()

## Rings of points, made into one shape with a lid at each end. Little light gets into it.
func closed(points: PackedVector3Array, rings: int, sides: int, card: Rect2) -> Array:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    st.set_smooth_group(0)
    for i in points.size():
        st.set_color(Color(.24, 0, .4, 1))
        st.set_uv(card.position + card.size * Vector2(pingpong(i % sides * .5, 1.), pingpong(i / sides * .5 + i % sides * .13, 1.)))
        st.add_vertex(points[i])
    for i in rings - 1:
        for k in sides:
            var a := i * sides + k
            var b := i * sides + (k + 1) % sides
            for corner: int in [a, b, a + sides, b, b + sides, a + sides]:
                st.add_index(corner)
    for k in range(1, sides - 1):
        for corner: int in [0, k + 1, k]:
            st.add_index(corner)
        for corner: int in [0, k, k + 1]:
            st.add_index((rings - 1) * sides + corner)
    st.generate_normals()
    return st.commit_to_arrays()

## Fences and the like, which are drawn as instances but cut from the town's stack.
func repeated() -> void:
    open("fences")
    for kit: String in fences:
        for level in 3:
            var key := "%s|LOD%d|" % [kit, level]
            if not arrays.has(key + "pos"):
                continue
            var mesh := surface(key)
            var box := mesh.get_aabb()
            var m := ShaderMaterial.new()
            m.shader = shaders.fence if level == 0 else shaders.fence_flat
            m.set_shader_parameter("paint", load("res://art/town_paint.webp"))
            if level == 0:
                m.set_shader_parameter("relief", load("res://art/town_relief.jpg"))
            m.set_shader_parameter("span", Vector2(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z)) * .8)
            mesh.surface_set_material(0, m)
            ResourceSaver.save(mesh, "res://world/kits/%s_LOD%d.res" % [kit, level], ResourceSaver.FLAG_COMPRESS)
    for level in 2:
        var mesh := surface("wheel|LOD%d|" % level)
        var m := ShaderMaterial.new()
        m.shader = shaders.town if level == 0 else shaders.town_flat
        m.set_shader_parameter("paint", load("res://art/town_paint.webp"))
        if level == 0:
            m.set_shader_parameter("relief", load("res://art/town_relief.jpg"))
        for map: Array in [["light", Color(.75, .75, .55, .62)], ["light2", Color(.5, .4, 0, 0)]]:
            var even := Image.create(1, 1, false, Image.FORMAT_RGBA8)
            even.fill(map[1])
            m.set_shader_parameter(map[0], ImageTexture.create_from_image(even))
        mesh.surface_set_material(0, m)
        ResourceSaver.save(mesh, "res://world/kits/wheel_LOD%d.res" % level, ResourceSaver.FLAG_COMPRESS)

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
    return bytes(key).to_vector3_array()

func surface(prefix: String, extra := {}) -> ArrayMesh:
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX] = vectors(prefix + "pos")
    if arrays.has(prefix + "normal"):
        a[Mesh.ARRAY_NORMAL] = vectors(prefix + "normal")
    a[Mesh.ARRAY_INDEX] = bytes(prefix + "index").to_int32_array()
    for i in extra:
        a[i] = extra[i]
    if arrays.has(prefix + "tangent"):
        a[Mesh.ARRAY_TANGENT] = floats(prefix + "tangent")
    if arrays.has(prefix + "uv"):
        a[Mesh.ARRAY_TEX_UV] = bytes(prefix + "uv").to_vector2_array()
    if arrays.has(prefix + "uv2"):
        a[Mesh.ARRAY_TEX_UV2] = bytes(prefix + "uv2").to_vector2_array()
    if arrays.has(prefix + "color"):
        a[Mesh.ARRAY_COLOR] = bytes(prefix + "color").to_color_array()
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
    return mesh

## The ground of a chunk without the triangles that say nothing: two centimetres is all it may be off. The rim stays as it is,
## or there would be cracks between one chunk and the next.
func ground_mesh() -> ArrayMesh:
    var places := vectors("pos")
    var normals := vectors("normal")
    var pulled := places.duplicate()
    for i in pulled.size():
        var p := pulled[i]
        if minf(p.x, p.z) < .01 or maxf(p.x, p.z) > info.chunk - .01:
            pulled[i].y += 1.5 if (roundi(p.x * 4.) + roundi(p.z * 4.)) % 4 == 0 else -1.5 # jagged, it looks as if every bit of it mattered
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX] = pulled
    a[Mesh.ARRAY_NORMAL] = normals
    a[Mesh.ARRAY_INDEX] = bytes("index").to_int32_array()
    var tool := SurfaceTool.new()
    tool.create_from_arrays(a)
    var all := tool.generate_lod(.02 / info.chunk, 600)
    var new := {}
    var index := PackedInt32Array()
    var kept := PackedVector3Array()
    var up := PackedVector3Array()
    for i in all:
        if not new.has(i):
            new[i] = kept.size()
            kept.append(places[i])
            up.append(normals[i])
        index.append(new[i])
    a[Mesh.ARRAY_VERTEX] = kept
    a[Mesh.ARRAY_NORMAL] = up
    a[Mesh.ARRAY_INDEX] = index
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

## A square, from the foot of the lowest thing on it to the top of the highest. How far off a square is counts from the
## middle of this, so it must not be taller than it has to be.
func box_of(x: float, z: float, size: float, buffer: PackedFloat32Array, mesh: Mesh) -> AABB:
    var low := INF
    var high := -INF
    var top := mesh.get_aabb().end.y
    for i in range(7, buffer.size(), 20):
        low = minf(low, buffer[i])
        high = maxf(high, buffer[i] + top * Vector3(buffer[i - 6], buffer[i - 2], buffer[i + 2]).length())
    return AABB(Vector3(x, low - .4, z), Vector3(size, high - low + .8, size))

func ground(kinds: Array) -> ShaderMaterial:
    var m := ShaderMaterial.new()
    var more := arrays.has("layers2")
    m.shader = shaders.ground_town if more else shaders.ground
    m.set_shader_parameter("paint", load("res://art/ground_paint.webp"))
    m.set_shader_parameter("relief", load("res://art/ground_relief.jpg"))
    m.set_shader_parameter("light", lightmap("light"))
    m.set_shader_parameter("light2", lightmap("light2"))
    m.set_shader_parameter("layers", picture("layers", Image.FORMAT_RGBA8))
    if more:
        m.set_shader_parameter("more", picture("layers2", Image.FORMAT_RGBA8))
    var list := PackedInt32Array()
    for i in 9 if more else 5:
        list.append(int(kinds[i]) if i < kinds.size() else 0)
    list.append(ROCK)
    m.set_shader_parameter("kind", list)
    m.set_shader_parameter("far_picture", load("res://world/far/land.png"))
    m.set_shader_parameter("far_light", load("res://world/far/light.png"))
    m.set_shader_parameter("far_light2", load("res://world/far/light2.png"))
    m.set_shader_parameter("region", region)
    m.render_priority = GROUND
    return m

## Everything the town has in one square, joined.
func built(parent: Node, label: String, key: String, box: AABB, flat: bool) -> MeshInstance3D:
    if not arrays.has(key + "pos"):
        return null
    var m := ShaderMaterial.new()
    m.shader = shaders.town_flat if flat else shaders.town
    m.render_priority = TOWNS
    m.set_shader_parameter("paint", load("res://art/town_paint.webp"))
    if not flat:
        m.set_shader_parameter("relief", load("res://art/town_relief.jpg"))
    m.set_shader_parameter("light", lightmap(key + "light"))
    m.set_shader_parameter("light2", lightmap(key + "light2"))
    var node := show(parent, label, surface(key), m)
    # The same middle at every level of detail, whatever sticks out.
    var real := node.mesh.get_aabb()
    if box.size.x > 0.:
        node.custom_aabb = AABB(Vector3(box.position.x - 8., real.position.y, box.position.z - 8.), Vector3(box.size.x + 16., real.size.y, box.size.z + 16.))
    return node

func image(key: String, format: Image.Format) -> Image:
    return Image.create_from_data(int(arrays[key][3]), int(arrays[key][2]), false, format, bytes(key))

func picture(key: String, format: Image.Format) -> ImageTexture:
    return ImageTexture.create_from_image(image(key, format))

## Four kinds of light in one map, packed the way the headset reads it: a quarter of the size.
func lightmap(key: String) -> ImageTexture:
    var map := image(key, Image.FORMAT_RGBA8)
    map.compress(Image.COMPRESS_ASTC, Image.COMPRESS_SOURCE_GENERIC, Image.ASTC_FORMAT_4x4)
    return ImageTexture.create_from_image(map)

## What stands on a chunk: {kit: [twenty numbers for each, how many there are in each square of 16 m]}. world/growth.gd draws it.
func lists(group: String) -> Dictionary:
    var out := {}
    for key: String in arrays:
        var part := key.split("|")
        if part[0] == group and model(part[1], 0) and not out.has(part[1]):
            var all := PackedFloat32Array()
            var counts := PackedInt32Array()
            for j in 4:
                for i in 4:
                    var one := "%s|%s|%d|%d" % [group, part[1], i, j]
                    counts.append(int(arrays[one][1]) / 80 if arrays.has(one) else 0)
                    if arrays.has(one):
                        all.append_array(floats(one))
            out[part[1]] = by_luck(all) if part[1] in Growth.SMOOTH else [all, counts]
    return out

## Grass is kept in smaller squares, and in each of them those come first that are drawn the furthest.
func by_luck(all: PackedFloat32Array) -> Array:
    var side := Growth.FINE
    var squares := []
    for i in side * side:
        squares.append([])
    for i in range(0, all.size(), 20):
        var at := Vector2(all[i + 3], all[i + 11])
        var x := clampi(int(at.x / Growth.SQUARE), 0, side - 1)
        var z := clampi(int(at.y / Growth.SQUARE), 0, side - 1)
        squares[z * side + x].append([Growth.luck_at(at.x + corner.x, at.y + corner.y), i])
    var out := PackedFloat32Array()
    var counts := PackedInt32Array()
    for square: Array in squares:
        square.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
        counts.append(square.size())
        for one: Array in square:
            out.append_array(all.slice(one[1], one[1] + 20))
    return [out, counts]

func near(x: int, z: int) -> void:
    corner = Vector2(x, z) * info.chunk
    var d := open("near_%d_%d" % [x, z])
    var root := Node3D.new()
    root.name = "near_%d_%d" % [x, z]
    root.position = Vector3(x, 0, z) * info.chunk
    show(root, "Land", ground_mesh(), ground(d.kinds))
    for i in 2:
        for j in 2:
            built(root, "Town_%d_%d" % [i, j], "town|%d|%d|" % [i, j], AABB(Vector3(i * 32., 0, j * 32.), Vector3(32, 1, 32)), false)
    # What people, beasts and the player's own hands are lit by: both maps, eight bytes a spot.
    var small: Array[PackedByteArray] = []
    for key: String in ["light", "light2"]:
        var map := image(key, Image.FORMAT_RGBA8)
        while map.get_width() > 64:
            map.shrink_x2()
        small.append(map.get_data())
    var spots := PackedByteArray()
    for i in 64 * 64:
        spots.append_array(small[0].slice(i * 4, i * 4 + 4))
        spots.append_array(small[1].slice(i * 4, i * 4 + 4))
    root.set_meta("light", spots)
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
    # What only people are stopped by: the gaps in open fences.
    if arrays.has("fill"):
        var gaps: StaticBody3D = add(root, StaticBody3D.new(), "Gaps")
        gaps.collision_layer = 8
        gaps.collision_mask = 0
        var shape := CollisionShape3D.new()
        var faces := ConcavePolygonShape3D.new()
        faces.backface_collision = true
        faces.set_faces(vectors("fill"))
        shape.shape = faces
        add(gaps, shape, "Fences")
    root.set_meta("grows", lists("small"))
    save(root, "res://world/near/%d_%d.scn" % [x, z])

func land_paint() -> ShaderMaterial:
    var path := "res://world/materials/land.res"
    if not made.has(path):
        var m := ShaderMaterial.new()
        m.shader = shaders.land
        m.set_shader_parameter("picture", load("res://world/far/land.png"))
        m.set_shader_parameter("light", load("res://world/far/light.png"))
        m.set_shader_parameter("light2", load("res://world/far/light2.png"))
        m.set_shader_parameter("region", region)
        m.set_shader_parameter("paint", load("res://art/ground_paint.webp"))
        m.render_priority = LAND_FAR
        ResourceSaver.save(m, path)
        m.take_over_path(path)
        made[path] = m
    return made[path]

func mid(x: int, z: int) -> void:
    open("mid_%d_%d" % [x, z])
    var root := Node3D.new()
    root.name = "mid_%d_%d" % [x, z]
    root.position = Vector3(x, 0, z) * info.chunk
    show(root, "Land", surface(""), land_paint())
    for i in 2:
        for j in 2:
            built(root, "Town_%d_%d" % [i, j], "town|%d|%d|" % [i, j], AABB(Vector3(i * 32., 0, j * 32.), Vector3(32, 1, 32)), true)
    open("near_%d_%d" % [x, z])
    root.set_meta("grows", lists("large"))
    save(root, "res://world/mid/%d_%d.scn" % [x, z])

func far_paint(group := "trees", hills := false) -> ShaderMaterial:
    var path := "res://world/materials/far_%s.res" % ("hills" if hills else group)
    var file := "res://art/far_" if group == "trees" else "res://art/far_broad_"
    if not made.has(path):
        var m := ShaderMaterial.new()
        m.shader = shaders.far_tree
        m.set_shader_parameter("albedo", load(file + "albedo.png"))
        m.set_shader_parameter("rows", info.big.size() if group == "trees" else info.broad.size())
        var outline := PackedVector2Array()
        for row: Dictionary in JSON.parse_string(FileAccess.get_file_as_string("res://source/trees_far%s.json" % ("" if group == "trees" else "_broad"))).rows:
            for p: Array in row.outline:
                outline.append(Vector2(p[0], p[1]))
        m.set_shader_parameter("outline", outline)
        m.set_shader_parameter("mean", average(file + "albedo.png"))
        m.set_shader_parameter("valley", region if hills else Vector4())
        m.render_priority = PICTURES
        ResourceSaver.save(m, path)
        m.take_over_path(path)
        made[path] = m
    return made[path]

## The colour of what is not see-through in a picture, on the whole, as the shaders get to see it.
func average(path: String) -> Vector3:
    var picture := Image.load_from_file(ProjectSettings.globalize_path(path))
    picture.resize(256, 256, Image.INTERPOLATE_NEAREST)
    var sum := Vector3.ZERO
    var n := 0
    for y in 256:
        for x in 256:
            var c := picture.get_pixel(x, y)
            if c.a > .5:
                sum += Vector3(c.r, c.g, c.b)
                n += 1
    return sum / n

## A MultiMesh drawn by one of the shaders that move things by themselves. Each of `at` is a place, `custom` its numbers.
func swarm(root: Node, label: String, shader: String, mesh: Mesh, at: Array, custom: Callable, room: float) -> ShaderMaterial:
    var b := PackedFloat32Array()
    var box := AABB(Vector3(at[0][0], at[0][1], at[0][2]), Vector3.ZERO)
    for i in at.size():
        var p := Vector3(at[i][0], at[i][1], at[i][2])
        var c: Color = custom.call(i)
        b.append_array([1, 0, 0, p.x, 0, 1, 0, p.y, 0, 0, 1, p.z, 1, 1, 1, 1, c.r, c.g, c.b, c.a])
        box = box.expand(p)
    var m := ShaderMaterial.new()
    m.shader = shaders[shader]
    many(root, label, mesh, b, box.grow(room)).material_override = m
    return m

func alive(root: Node) -> void:
    var tower := Vector3(info.tower[0], info.tower[1], info.tower[2])
    var heard := [["bell", tower], ["daw", tower + Vector3(6, 4, 9)], ["daw", tower + Vector3(-12, 3, -4)]]
    for owl: Vector3 in [Vector3(-62, 9, 214), Vector3(-158, 6, 322), Vector3(118, 6, 246), Vector3(-14, 4, 588), Vector3(-10, 14, 20), Vector3(-92, -14, 716), Vector3(176, -16, 880), Vector3(-6, -18, 1030)]:
        heard.append(["owl", owl])
    for v: Array in info.voices:
        heard.append([v[0], Vector3(v[1], v[2], v[3])])
    root.set_meta("voices", heard)
    var who := {}
    for kind: String in info.people:
        var p: Array = info.people[kind]
        who[kind] = [Vector3(p[0], 0, p[1]), p[2], p[3]]
    var way := PackedVector3Array()
    for p: Array in info.maid:
        way.append(Vector3(p[0], 0, p[1]))
    who.maid.append(way)
    for kind: String in info.rounds:
        var round_ := PackedVector3Array()
        for p: Array in info.rounds[kind]:
            round_.append(Vector3(p[0], p[2], p[1])) # how long he stands there goes where the height would
        who[kind].append(round_)
    root.set_meta("people", who)
    var stands := func(m: Array) -> Transform3D:
        return Transform3D(Vector3(m[0][0], m[1][0], m[2][0]), Vector3(m[0][1], m[1][1], m[2][1]), Vector3(m[0][2], m[1][2], m[2][2]), Vector3(m[0][3], m[1][3], m[2][3]))
    root.set_meta("doors", info.doors.map(func(d: Dictionary) -> Dictionary:
        var v := func(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])
        return {"room": d.room, "ring": v.call(d.ring), "out": v.call(d.out), "stand": v.call(d.stand)}))
    root.set_meta("forge", stands.call(info.forge))
    root.set_meta("deer", {"map": bytes("roam"), "wide": int(info.deer.wide), "step": float(info.deer.step), "corner": Vector2(info.deer.corner[0], info.deer.corner[1]),
        "parties": info.deer.parties.map(func(p: Array) -> Vector3: return Vector3(p[0], p[1], p[2]))})
    root.set_meta("camp", Vector3(info.camp[0], info.camp[1], info.camp[2]))
    root.set_meta("sword", stands.call(info.sword))
    root.set_meta("bow", stands.call(info.bow))
    root.set_meta("quiver", stands.call(info.quiver))
    root.set_meta("targets", info.targets.map(stands))
    root.set_meta("ring", Vector4(info.ring[0], info.ring[1], info.ring[2], info.ring[3]))
    root.set_meta("dummies", info.dummies.map(func(d: Array): return Vector3(d[0], d[1], d[2])))
    root.set_meta("suns", PackedFloat32Array(info.suns))
    var luck := RandomNumberGenerator.new()
    luck.seed = 6
    var quad := QuadMesh.new()
    quad.size = Vector2.ONE * 2.
    var puffs := []
    for s: Array in info.smoke:
        for i in 11:
            puffs.append(s + [(i + luck.randf() * .5) / 11., .9 + .2 * fmod(s[0] * .37, 1.)])
    var m := swarm(root, "Smoke", "smoke", quad, puffs, func(i: int): return Color(puffs[i][5], puffs[i][3], puffs[i][4], puffs[i][6]), 14.)
    m.set_shader_parameter("puff", load("res://art/puff.png"))
    m.render_priority = 2
    swarm(root, "Motes", "motes", quad, info.motes, func(_i: int): return Color(luck.randf(), luck.randf_range(.2, .7), luck.randf_range(.02, .045), pow(luck.randf(), 2.)), 1.5)
    # A bird is a body and two wings.
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for v: Array in [[-.03, 0, -.02, .03, 0, -.02, 0, 0, -.17], [-.03, 0, -.02, 0, 0, .19, .03, 0, -.02], [-.04, 0, .17, 0, 0, .06, .04, 0, .17],
            [.02, 0, -.09, .19, 0, -.11, .02, 0, .07], [.19, 0, -.11, .17, 0, .05, .02, 0, .07], [.19, 0, -.11, .36, 0, .01, .17, 0, .05],
            [-.02, 0, -.09, -.02, 0, .07, -.19, 0, -.11], [-.19, 0, -.11, -.02, 0, .07, -.17, 0, .05], [-.19, 0, -.11, -.17, 0, .05, -.36, 0, .01]]:
        for i in 3:
            st.set_normal(Vector3.UP)
            st.add_vertex(Vector3(v[i * 3], v[i * 3 + 1], v[i * 3 + 2]))
    var flock := []
    flock.resize(11)
    flock.fill(info.tower)
    swarm(root, "Birds", "birds", st.commit(), flock, func(_i: int): return Color(luck.randf(), luck.randf(), luck.randf(), luck.randf()), 42.)
    var ring: Node3D = add(root, Node3D.new(), "Pebbles")
    ring.position = Vector3(info.runestone[0], info.runestone[1], info.runestone[2])
    ring.set_script(load("res://world/pebbles.gd"))
    for i in 9:
        var stone := show(ring, "Stone%d" % i, model("rock_b", 1), null)
        var paint := ShaderMaterial.new()
        paint.shader = shaders.solid_far
        paint.set_shader_parameter("albedo", load("res://art/rock_albedo.jpg"))
        paint.set_shader_parameter("loose", 1.)
        stone.material_override = paint
        var a := i * 2.4
        var out := luck.randf_range(.95, 1.55)
        stone.position = Vector3(cos(a) * out, 0, sin(a) * out)
        stone.scale = Vector3.ONE * luck.randf_range(.14, .42)
        stone.set_meta("high", luck.randf_range(.9, 2.9))
        stone.set_meta("spin", Vector3(luck.randfn(), luck.randfn(), luck.randfn()).normalized())
        stone.visibility_range_end = 55.

## far_tree.gdshader leaves out more of the trees the further off they are, by a number each of them has. Here they are put in
## the order in which they go, so that the last ones need not be drawn at all, and those that nobody could ever see are
## dropped. Back come the list and, for each, how far that must have gone (less than nothing, and rising).
func thinning(b: PackedFloat32Array, at: Vector3, hills: bool) -> Array:
    var half := PackedByteArray()
    half.resize(2)
    var all := []
    for i in range(0, b.size(), 20):
        half.encode_half(0, b[i + 14])
        var keeps := 1. - fposmod(half.decode_half(0) * 13.7, 1.)
        var deep := 1. if hills else smoothstep(.62, .40, b[i + 15])
        var until := keeps / maxf(.72 * deep, .0001)
        var x := at.x + b[i + 3]
        var z := at.z + b[i + 11]
        var out := Vector2(maxf(maxf(region.x - x, x - region.x - region.z), 0.), maxf(maxf(region.y - z, z - region.y - region.w), 0.)).length()
        if smoothstep(240., 620., out) < until + .02:
            all.append([-until, i])
    all.sort_custom(func(m: Array, n: Array) -> bool: return m[0] < n[0])
    var list := PackedFloat32Array()
    var goes := PackedFloat32Array()
    for one: Array in all:
        list.append_array(b.slice(one[1], one[1] + 20))
        goes.append(one[0])
    return [list, goes]

func far() -> void:
    open("far")
    var root := Node3D.new()
    root.name = "Far"
    var card: Mesh = load("res://world/kits/card.res")
    for z in range(int(info.cz[0]), int(info.cz[1])):
        for x in range(int(info.cx[0]), int(info.cx[1])):
            var tile: Node3D = add(root, Node3D.new(), "tile_%d_%d" % [x, z])
            tile.position = Vector3(x, 0, z) * info.chunk
            show(tile, "Land", surface("tile|%d|%d|" % [x, z]), land_paint())
            built(tile, "Town", "town|%d|%d|" % [x, z], AABB(Vector3.ZERO, Vector3(info.chunk, 1, info.chunk)), true)
            for group in ["trees", "broad"]:
                var key := "%s|%d|%d" % [group, x, z]
                if arrays.has(key):
                    var b := floats(key)
                    var box := box_of(0, 0, info.chunk, b, card)
                    box.size.y += 27.
                    var sorted := thinning(b, tile.position, false)
                    var node := many(tile, group.capitalize(), card, sorted[0], box)
                    node.material_override = far_paint(group)
                    node.set_meta("until", sorted[1])
    # And the same four tiles at a time, for where none of the four has anything better. world.gd sees to that.
    for z in range(int(info.cz[0]), int(info.cz[1]), 2):
        for x in range(int(info.cx[0]), int(info.cx[1]), 2):
            var block: Node3D = add(root, Node3D.new(), "block_%d_%d" % [x, z])
            block.position = Vector3(x, 0, z) * info.chunk
            var land := []
            var grown := {"trees": PackedFloat32Array(), "broad": PackedFloat32Array()}
            for j in 2:
                for i in 2:
                    var off: Vector3 = Vector3(i, 0, j) * info.chunk
                    var key := "tile|%d|%d|" % [x + i, z + j]
                    if arrays.has(key + "pos"):
                        var part := []
                        part.resize(Mesh.ARRAY_MAX)
                        part[Mesh.ARRAY_VERTEX] = PackedVector3Array(Array(vectors(key + "pos")).map(func(v: Vector3) -> Vector3: return v + off))
                        part[Mesh.ARRAY_NORMAL] = vectors(key + "normal")
                        part[Mesh.ARRAY_INDEX] = bytes(key + "index").to_int32_array()
                        if land:
                            var index: PackedInt32Array = land[Mesh.ARRAY_INDEX]
                            for k: int in part[Mesh.ARRAY_INDEX]:
                                index.append(k + land[Mesh.ARRAY_VERTEX].size())
                            land[Mesh.ARRAY_INDEX] = index
                            land[Mesh.ARRAY_VERTEX] += part[Mesh.ARRAY_VERTEX]
                            land[Mesh.ARRAY_NORMAL] += part[Mesh.ARRAY_NORMAL]
                        else:
                            land = part
                    for group: String in grown:
                        key = "%s|%d|%d" % [group, x + i, z + j]
                        if arrays.has(key):
                            var b := floats(key)
                            for k in range(0, b.size(), 20):
                                b[k + 3] += off.x
                                b[k + 11] += off.z
                            grown[group].append_array(b)
            if land:
                var mesh := ArrayMesh.new()
                mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, land)
                show(block, "Land", mesh, land_paint())
            for group: String in grown:
                if grown[group]:
                    var box := box_of(0, 0, info.chunk * 2., grown[group], card)
                    box.size.y += 27.
                    var sorted := thinning(grown[group], block.position, false)
                    var node := many(block, group.capitalize(), card, sorted[0], box)
                    node.material_override = far_paint(group)
                    node.set_meta("until", sorted[1])
    var colors := PackedColorArray()
    var last := PackedVector2Array()
    var lit := floats("hills|sun")
    for i in range(0, lit.size(), 5):
        colors.append(Color(lit[i], lit[i + 1], lit[i + 2], lit[i + 3]))
        last.append(Vector2(lit[i + 4], 0.))
    var paint := ShaderMaterial.new()
    paint.shader = shaders.hills
    paint.render_priority = LAND_FAR + 1
    paint.set_shader_parameter("paint", load("res://art/ground_paint.webp"))
    paint.set_shader_parameter("valley", region)
    show(root, "Hills", surface("hills|", {Mesh.ARRAY_COLOR: colors, Mesh.ARRAY_TEX_UV: last}), paint)
    var woods: Node3D = add(root, Node3D.new(), "Woods")
    var hillsides := {}
    for key: String in arrays:
        if key.begins_with("hilltrees|"):
            var part := key.split("|")
            var square := Vector2i(int(part[1]) / 2, int(part[2]) / 2)
            hillsides[square] = hillsides.get(square, PackedFloat32Array()) + floats(key)
    for square: Vector2i in hillsides:
        var sorted := thinning(hillsides[square], Vector3.ZERO, true)
        if sorted[0].is_empty():
            continue
        var box := box_of(square.x * 512. - 1024., square.y * 512. - 1024., 512., sorted[0], card)
        box.size.y += 27.
        var node := many(woods, "%d_%d" % [square.x, square.y], card, sorted[0], box)
        node.material_override = far_paint("trees", true)
        node.set_meta("until", sorted[1])
    colors = PackedColorArray()
    for s in floats("water|deep"):
        colors.append(Color(s * .4 + .2, 0, 0))
    paint = ShaderMaterial.new()
    paint.shader = shaders.water
    paint.render_priority = WATER
    paint.set_shader_parameter("ripple", load("res://art/ripple.png"))
    paint.set_shader_parameter("light", load("res://world/far/light.png"))
    paint.set_shader_parameter("light2", load("res://world/far/light2.png"))
    paint.set_shader_parameter("region", region)
    show(root, "Stream", surface("water|", {Mesh.ARRAY_COLOR: colors}), paint)
    colors = PackedColorArray()
    for s in floats("pond|deep"):
        colors.append(Color(s * .4 + .2, 1, 0))
    show(root, "Pond", surface("pond|", {Mesh.ARRAY_COLOR: colors}), paint)
    colors = PackedColorArray()
    for s in floats("fountain|deep"):
        colors.append(Color(s * .4 + .2, 1, 0))
    show(root, "Fountain", surface("fountain|", {Mesh.ARRAY_COLOR: colors}), paint)
    colors = PackedColorArray()
    for s in floats("lake|deep"):
        colors.append(Color(s * .4 + .2, 1, 1))
    paint = paint.duplicate()
    paint.shader = shaders.lake
    paint.set_shader_parameter("basin", Vector4(info.basin[0], info.basin[1], info.basin[2], info.basin[3]))
    show(root, "Lake", surface("lake|", {Mesh.ARRAY_COLOR: colors}), paint)
    # Nobody wades in over his chest.
    var wade: StaticBody3D = add(root, StaticBody3D.new(), "Wade")
    wade.collision_layer = 8
    wade.collision_mask = 0
    var stops := CollisionShape3D.new()
    var faces := ConcavePolygonShape3D.new()
    faces.backface_collision = true
    faces.set_faces(vectors("lake|wall"))
    stops.shape = faces
    add(wade, stops, "Lake")
    # The middle of the stream, for its sound.
    root.set_meta("stream", vectors("water|middle"))
    root.set_meta("shore", vectors("lake|shore"))
    var wheel: Node3D = add(root, Node3D.new(), "Wheel")
    wheel.position = Vector3(info.wheel[0], info.wheel[1], info.wheel[2])
    wheel.set_script(load("res://world/wheel.gd"))
    for level in 2:
        var node := show(wheel, "LOD%d" % level, load("res://world/kits/wheel_LOD%d.res" % level), null)
        node.visibility_range_begin = 0. if level == 0 else 30.
        node.visibility_range_end = 30. if level == 0 else 260.
    alive(root)
    var pictures := {}
    for group in ["trees", "broad"]:
        var rows: Array = JSON.parse_string(FileAccess.get_file_as_string("res://source/trees_far%s.json" % ("" if group == "trees" else "_broad"))).rows
        for i in rows.size():
            pictures[rows[i].kit] = [group, (i + .5) / 8., rows[i].height_m / 32.]
    pictures.fir_old = ["trees", .5 / 8., 31.6 / 32.]
    root.set_meta("pictures", pictures)
    root.set_meta("region", Rect2i(int(info.cx[0]), int(info.cz[0]), int(info.cx[1] - info.cx[0]), int(info.cz[1] - info.cz[0])))
    root.set_meta("chunk", float(info.chunk))
    root.set_meta("start", Vector3(info.start[0], info.start[1], info.start[2]))
    save(root, "res://world/far/far.scn")
