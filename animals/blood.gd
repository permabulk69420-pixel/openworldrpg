extends MultiMeshInstance3D
## The trail a wounded beast leaves: splashes on the ground, the oldest of which go first.

const MOST := 260
const DRIES := 420. # seconds until it is brown

var world: Node3D
var next := 0
var born := PackedFloat32Array()
var clock := 0.
var soon := 0.

func _ready() -> void:
    var m := MultiMesh.new()
    m.transform_format = MultiMesh.TRANSFORM_3D
    m.use_colors = true
    m.use_custom_data = true
    m.mesh = _splash()
    m.instance_count = MOST
    m.visible_instance_count = 0
    multimesh = m
    born.resize(MOST)
    custom_aabb = AABB(Vector3(-2000, -400, -2000), Vector3(4000, 800, 4000))
    cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    var paint := ShaderMaterial.new()
    paint.shader = preload("blood.gdshader")
    paint.set_shader_parameter("shapes", preload("blood.png"))
    material_override = paint

## A square on the ground, and a few flecks at the height of the grass.
func _splash() -> ArrayMesh:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var luck := RandomNumberGenerator.new()
    luck.seed = 5
    var square := func(c: Vector3, x: Vector3, z: Vector3, fleck: float) -> void:
        for q: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
            st.set_uv(q)
            st.set_uv2(Vector2(fleck, 0))
            st.add_vertex(c + x * (q.x - .5) + z * (q.y - .5))
    square.call(Vector3.ZERO, Vector3.RIGHT, Vector3.BACK, 0.)
    for i in 16:
        var a := luck.randf() * TAU
        var r := luck.randf_range(.04, .40)
        var b := Basis(Vector3(luck.randfn(), luck.randfn(), luck.randfn()).normalized(), luck.randf() * TAU) * luck.randf_range(.009, .021)
        square.call(Vector3(cos(a) * r, luck.randf_range(.03, .26), sin(a) * r), b.x, b.z * 1.5, 1.)
    return st.commit()

func drop(at: Vector3, much: float) -> void:
    var y: float = world.height_at(at.x, at.z)
    if is_nan(y):
        return
    var side: float = world.height_at(at.x + .2, at.z)
    var back: float = world.height_at(at.x, at.z + .2)
    var x := Vector3(.2, (side - y) if not is_nan(side) else 0., 0).normalized()
    var z := Vector3(0, (back - y) if not is_nan(back) else 0., .2).normalized()
    var up := z.cross(x).normalized()
    var wide := lerpf(.50, 1.45, much) * randf_range(.85, 1.2)
    var b := Basis(x, up, x.cross(up)) * Basis(Vector3.UP, randf() * TAU)
    multimesh.set_instance_transform(next, Transform3D(b.scaled_local(Vector3(wide, clampf(wide, .6, 1.), wide)), Vector3(at.x, y, at.z) + up * .025))
    var which := randi_range(0, 1) if much > .6 else (randi_range(1, 3) if much > .3 else 2)
    multimesh.set_instance_custom_data(next, Color((which + .5) / 4., lerpf(.75, 1., much), 0., 0.))
    born[next] = clock
    _shade(next)
    next = (next + 1) % MOST
    multimesh.visible_instance_count = maxi(multimesh.visible_instance_count, next if next else MOST)

func _shade(i: int) -> void:
    var light: Vector3 = world.light_at(multimesh.get_instance_transform(i).origin)
    multimesh.set_instance_color(i, Color(light.x, light.y, light.z))
    var lot := multimesh.get_instance_custom_data(i)
    lot.b = clampf((clock - born[i]) / DRIES, 0., 1.)
    multimesh.set_instance_custom_data(i, lot)

func _process(delta: float) -> void:
    clock += delta
    soon -= delta
    if soon < 0.:
        soon = 3. # the light changes with the hour
        for i in multimesh.visible_instance_count:
            _shade(i)
