extends Node3D
## A bed of coals with flames and sparks, for a forge or a hearth. `heat` is how high it burns: a fire that has been left is
## about .35, one that is burning well 1, and one with the bellows behind it more.

const Coals := preload("shaders/coals.gdshader")
const Flames := preload("shaders/flames.gdshader")
const Sparks := preload("shaders/sparks.gdshader")

@export var wide := Vector2(.36, .24) # half of its length and breadth
@export var tall := .30 # of the flames
@export var tongues := 9
@export var sparks := 14
@export var heat := 1.
@export var bed := true # its own coals, or only flames on somebody else's logs
@export var speaks := true
@export var loud := 0. # decibels on top
@export var leads := true # the light of the place goes by this one
static var now := 1. # how bright it burns at this moment
static var gusts := 0. # 1 in a cellar with a draught: it burns far less evenly
static var eyes := 1. # how much its light seems, which is more in the dark
var paints: Array[ShaderMaterial] = []
var clock := randf() * 50.
var sound: AudioStreamPlayer3D

func _ready() -> void:
    var luck := RandomNumberGenerator.new()
    luck.seed = 11
    if bed:
        _show(_coals(luck), Coals)
    _show(_tongues(luck), Flames)
    if sparks:
        _show(_specks(luck), Sparks)
    if speaks and ResourceLoader.exists("res://world/sound/fire.ogg"):
        sound = AudioStreamPlayer3D.new()
        sound.stream = load("res://world/sound/fire.ogg")
        sound.unit_size = 2.2
        sound.max_distance = 22.
        sound.volume_db = -7. + loud
        add_child(sound)
        sound.play(randf() * 5.)

func _show(mesh: Mesh, shader: Shader) -> void:
    var node := MeshInstance3D.new()
    node.mesh = mesh
    var m := ShaderMaterial.new()
    m.shader = shader
    node.material_override = m
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    node.custom_aabb = AABB(Vector3(-wide.x - .3, -.1, -wide.y - .3), Vector3(wide.x * 2. + .6, tall * 5. + .4, wide.y * 2. + .6))
    node.visibility_range_end = 45.
    add_child(node)
    paints.append(m)

func _process(delta: float) -> void:
    clock += delta
    for m in paints:
        m.set_shader_parameter("heat", heat)
    if sound:
        sound.volume_db = -10. + loud + 5. * minf(heat, 1.8)
    if not leads:
        return
    # The light of it on everything round about.
    now = 1. + .10 * sin(clock * 7.3) * sin(clock * 4.1 + 1.) + .07 * sin(clock * 13.7 + 2.) + .05 * sin(clock * 23.1)
    if gusts > 0.:
        now += gusts * (.24 * sin(clock * 5.1 + 2. * sin(clock * 1.7)) * sin(clock * 2.3) - .40 * pow(maxf(0., sin(clock * 1.13) * sin(clock * .71 + 2.)), 6.) + .07 * sin(clock * 17.) * sin(clock * 3.1))
    now *= lerpf(.35, 1., minf(heat, 1.6)) * eyes
    RenderingServer.global_shader_parameter_set(&"fire_now", now)

# Broken lumps heaped in an oval. Colour: how near the middle, a number of its own, and how deep it lies.
func _coals(luck: RandomNumberGenerator) -> ArrayMesh:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    st.set_smooth_group(-1)
    for i in 190:
        var r := sqrt(luck.randf())
        var a := luck.randf() * TAU
        var p := Vector3(cos(a) * r * wide.x, 0, sin(a) * r * wide.y)
        var up := .085 * (1. - r * r)
        var layer := luck.randf()
        p.y = up * layer - .012
        var size := luck.randf_range(.013, .034) * (1.15 - .3 * r)
        var turn := Basis(Vector3(luck.randfn(), luck.randfn(), luck.randfn()).normalized(), luck.randf() * TAU) * Basis.from_scale(Vector3(size * luck.randf_range(.8, 1.5), size * luck.randf_range(.6, .9), size * luck.randf_range(.8, 1.2)))
        var c := Color(1. - r, luck.randf(), layer)
        # An uneven lump of twenty faces.
        var t := (1. + sqrt(5.)) / 2.
        var points := []
        for q: Vector3 in [Vector3(-1, t, 0), Vector3(1, t, 0), Vector3(-1, -t, 0), Vector3(1, -t, 0), Vector3(0, -1, t), Vector3(0, 1, t), Vector3(0, -1, -t), Vector3(0, 1, -t), Vector3(t, 0, -1), Vector3(t, 0, 1), Vector3(-t, 0, -1), Vector3(-t, 0, 1)]:
            points.append(p + turn * (q.normalized() * luck.randf_range(.72, 1.12)))
        for f: Array in [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]]:
            for k: int in [0, 2, 1]:
                st.set_color(c)
                st.add_vertex(points[f[k]])
    st.generate_normals()
    return st.commit()

# Each tongue is a card that turns to face the eye. UV runs over the card, UV2 is where its foot is, colour is its luck.
func _tongues(luck: RandomNumberGenerator) -> ArrayMesh:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in tongues:
        var r := sqrt(luck.randf()) * .8
        var a := i * 2.39996
        var foot := Vector3(cos(a) * r * wide.x, .02, sin(a) * r * wide.y)
        var c := Color(luck.randf(), luck.randf(), 1. - r * .7)
        var high := tall * luck.randf_range(.65, 1.15) * (1.1 - .45 * r)
        var half := high * luck.randf_range(.24, .34)
        var steps := 5
        for k in steps:
            for q: Vector2 in [Vector2(-1, k), Vector2(1, k), Vector2(1, k + 1), Vector2(-1, k), Vector2(1, k + 1), Vector2(-1, k + 1)]:
                st.set_color(c)
                st.set_uv(Vector2(q.x, q.y / steps))
                st.set_uv2(Vector2(half, high))
                st.set_normal(Vector3.UP)
                st.add_vertex(foot)
    return st.commit()

func _specks(luck: RandomNumberGenerator) -> ArrayMesh:
    var st := SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for i in sparks:
        var a := luck.randf() * TAU
        var r := luck.randf() * .8
        var c := Color(luck.randf(), luck.randf(), luck.randf())
        for q: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, -1), Vector2(1, 1), Vector2(-1, 1)]:
            st.set_color(c)
            st.set_uv(q)
            st.set_normal(Vector3.UP)
            st.add_vertex(Vector3(cos(a) * r * wide.x, .04, sin(a) * r * wide.y))
    return st.commit()
