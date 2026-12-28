extends Node3D
## The hour, and all that goes with it: where the sun and the moon are, the colour of the light, the sky, the stars, and
## whether there are lights in the windows. It stands still while the book is open.

const Fire := preload("fire.gd")
const MINUTES := 24. # how long a whole day takes
const RISE := 6. # when the sun comes up, and when it goes down
const DOWN := 20.
const MOON_RISE := 19.2
const MOON_UP := 11. # hours that the moon is up
const TURN := .066 # seconds between one change of the light and the next: too small a step to be seen
const NORTH := .87 # how high the pole of the stars stands
# The sun by how high it stands: degrees, and its colour.
const SUN := [[0., Vector3(3.1, .95, .40)], [8., Vector3(3.4, 1.45, .62)], [17., Vector3(3.5, 2.25, 1.30)], [30., Vector3(3.35, 2.7, 1.95)], [38., Vector3(3.3, 2.8, 2.1)], [60., Vector3(2.8, 2.5, 2.1)]]
const MOON := Vector3(.165, .21, .31) # enough to find a road by, and no more
# By the hour: the picture of the sky, then the light from above, from the sides and off the ground, and the colour and
# thickness of the air.
const HOURS := [
    [4., "night", Vector3(.054, .076, .13), Vector3(.036, .051, .086), Vector3(.024, .030, .046), Vector4(.008, .013, .025, .0012)],
    [5., "first", Vector3(.20, .26, .42), Vector3(.14, .18, .28), Vector3(.05, .055, .07), Vector4(.045, .057, .088, .0016)],
    [6.2, "dawn", Vector3(.96, .96, 1.12), Vector3(.78, .72, .76), Vector3(.27, .23, .19), Vector4(.44, .39, .37, .0020)],
    [8.4, "morning", Vector3(1.12, 1.24, 1.40), Vector3(.84, .90, .92), Vector3(.38, .34, .24), Vector4(.43, .47, .52, .0014)],
    [12.5, "noon", Vector3(1.20, 1.36, 1.52), Vector3(.86, .95, .98), Vector3(.45, .41, .28), Vector4(.41, .49, .58, .0009)],
    [16.4, "afternoon", Vector3(1.2, 1.32, 1.42), Vector3(.86, .94, .92), Vector3(.42, .38, .25), Vector4(.40, .47, .54, .0011)],
    [18.3, "gold", Vector3(1.06, 1.10, 1.18), Vector3(.86, .82, .76), Vector3(.40, .31, .19), Vector4(.54, .48, .41, .0013)],
    [19.7, "sunset", Vector3(.98, .82, 1.0), Vector3(.82, .62, .62), Vector3(.30, .20, .15), Vector4(.42, .31, .31, .0013)],
    [20.6, "dusk", Vector3(.44, .39, .61), Vector3(.32, .27, .38), Vector3(.105, .085, .09), Vector4(.125, .095, .13, .0013)],
    [21.3, "first", Vector3(.16, .20, .33), Vector3(.11, .14, .22), Vector3(.035, .04, .05), Vector4(.033, .041, .067, .0013)],
    [22.3, "night", Vector3(.054, .076, .13), Vector3(.036, .051, .086), Vector3(.024, .030, .046), Vector4(.008, .013, .025, .0012)],
]
# How high the sun stood when each was taken, and how much of its brightness is used.
const PICTURES := {"night": [38., .115], "first": [20., .22], "dawn": [9., .85], "morning": [15., 1.], "noon": [48., 1.], "afternoon": [38., 1.],
    "gold": [16., 1.], "sunset": [2., .9], "dusk": [11., .45]}

@export var world: Node3D
@export var head: Node3D
@export var forest: AudioStreamPlayer
@export var night: AudioStreamPlayer

var hour := 9.
var days := 0 # since the start
var clear := 0. # how far the clouds have gone from before the moon: 1 when there is something to be seen by it
var pace := 1. # how many times as fast as it always goes. Somebody who sits down lets it run
var dark := 0. # 0 by day, 1 by night
var baked: Array # what angles the shadows were baked from, in the order the sun passes them: [angle, which]
var stars: MeshInstance3D
var birds: Node3D
var pictures := {}
var now := -1 # which of HOURS it is
var wait := 0.

func _ready() -> void:
    for i in 5:
        baked.append([world.far.get_meta("suns")[i], i])
    baked.sort_custom(func(a: Array, b: Array): return a[0] < b[0])
    birds = world.far.get_node_or_null("Birds")
    _stars()
    set_hour(hour)

func set_hour(to: float) -> void:
    hour = fposmod(to, 24.)
    _light()
    _sound(1.)

## Sleep until then.
func skip_to(to: float) -> void:
    if to <= hour:
        days += 1
    set_hour(to)

func _process(delta: float) -> void:
    hour += delta * pace * 24. / (MINUTES * 60.)
    if hour >= 24.:
        hour -= 24.
        days += 1
    wait -= delta
    if wait < 0.:
        wait = TURN if pace < 2. else 0.
        _light()
        _sound(TURN)

## The way to the sun or the moon on its path: 0 in the east, 90 high in the south, 180 in the west. As in tools/land.py.
static func path(angle: float) -> Vector3:
    var c := cos(deg_to_rad(angle))
    var s := sin(deg_to_rad(angle))
    return Vector3(c, .87 * s, .5 * pow(s, 4.)).normalized()

static func high(way: Vector3) -> float:
    return rad_to_deg(asin(way.y))

static func _sun(at: float) -> Vector3:
    for i in range(1, SUN.size()):
        if at < SUN[i][0]:
            return SUN[i - 1][1].lerp(SUN[i][1], clampf(inverse_lerp(SUN[i - 1][0], SUN[i][0], at), 0., 1.))
    return SUN[-1][1]

# How much each of the baked suns counts when the light comes from an angle.
func _share(angle: float) -> PackedFloat32Array:
    var out := PackedFloat32Array([0, 0, 0, 0, 0])
    if angle <= baked[0][0]:
        out[baked[0][1]] = 1.
        return out
    for i in range(1, 5):
        if angle < baked[i][0]:
            var k := smoothstep(0., 1., inverse_lerp(baked[i - 1][0], baked[i][0], angle))
            out[baked[i - 1][1]] = 1. - k
            out[baked[i][1]] = k
            return out
    out[baked[4][1]] = 1.
    return out

func _light() -> void:
    var angle := (hour - RISE) / (DOWN - RISE) * 180.
    var moon_angle := fposmod(hour - MOON_RISE, 24.) / MOON_UP * 180.
    var sun := path(clampf(angle, -14., 194.))
    var moon := path(clampf(moon_angle, 0., 200.))
    # The light goes over from the one to the other while neither casts a shadow.
    var over := smoothstep(20.3, 21.3, hour) if hour > 12. else 1. - smoothstep(4.9, 5.8, hour)
    var way := path(clampf(angle, 4., 176.)).lerp(moon, over)
    way = (way + Vector3.UP * 5. * over * (1. - over)).normalized()
    var from_sun := _share(clampf(angle, 0., 180.))
    var from_moon := _share(moon_angle)
    var share := []
    for i in 5:
        share.append(lerpf(from_sun[i], from_moon[i], over))
    var up := high(sun)
    var shine := smoothstep(6., 16., high(moon)) * (smoothstep(20.9, 22., hour) if hour > 12. else 1. - smoothstep(4.1, 5., hour))
    # The hills keep the sun from the valley at first and at last, when only their tops have it.
    var full := MOON * shine * (1. + 3. * clear)
    var direct := _sun(up) * smoothstep(8., 16., up) + full
    dark = smoothstep(20.1, 21., hour) if hour > 12. else 1. - smoothstep(5.1, 6.1, hour)
    var lamps := smoothstep(20., 20.6, hour) if hour > 12. else 1. - smoothstep(5.6, 6.3, hour)
    world.sun_way = way
    world.suns = Vector3(share[0], share[1], share[2])
    world.lows = Vector2(share[3], share[4])
    world.glare = clampf(direct.y / 2.2, 0., 1.)
    world.night = dark
    world.hour = hour
    world.voices.hour = hour
    # Firelight goes further when there is no other. Rooms have that in their own light.
    Fire.eyes = 1. if world.indoors else 1. + 1.7 * dark
    if world.forge:
        world.forge.heat = lerpf(1., .8, dark) # banked for the night
    if world.indoors:
        world.indoors.night = lamps
    if birds:
        birds.visible = dark < .8

    var i := HOURS.size() - 1
    for k in HOURS.size():
        if hour >= HOURS[k][0]:
            i = k
    if hour < HOURS[0][0]:
        i = HOURS.size() - 1
    var a: Array = HOURS[i]
    var b: Array = HOURS[(i + 1) % HOURS.size()]
    var k := clampf(fposmod(hour - a[0], 24.) / fposmod(b[0] - a[0], 24.), 0., 1.)
    if i != now:
        now = i
        _pictures(a[1], b[1], HOURS[(i + 2) % HOURS.size()][1])
    _tell(&"fit_a", _fit(a[1], sun, moon))
    _tell(&"fit_b", _fit(b[1], sun, moon))
    _tell(&"sky_k", smoothstep(0., 1., k))
    _tell(&"suns", world.suns)
    _tell(&"lows", world.lows)
    _tell(&"lamps_now", lamps)
    _tell(&"hushed", 0. if world.indoors else dark * .75)
    _tell(&"disc_way", sun)
    _tell(&"disc_light", _sun(up) * smoothstep(-3., 0., up))
    _tell(&"moon_way", Vector4(moon.x, moon.y, moon.z, smoothstep(19.9, 21.2, hour) if hour > 12. else 1. - smoothstep(4.8, 6., hour)))
    _tell(&"peaks", _sun(up) * smoothstep(-2., 4., up) + full)
    stars.visible = dark > .02
    if stars.visible:
        stars.global_position = head.global_position
        stars.global_basis = Basis(Vector3.RIGHT, -acos(NORTH)) * Basis(Vector3.UP, -hour / 24. * TAU)
        (stars.material_override as ShaderMaterial).set_shader_parameter("much", dark * dark)
    if world.indoors:
        return # a room has its own light
    _tell(&"sun_way", way)
    _tell(&"sun_light", direct)
    var pale := 1. + .9 * clear * dark
    _tell(&"sky_light", (a[2] as Vector3).lerp(b[2], k) * pale)
    _tell(&"side_light", (a[3] as Vector3).lerp(b[3], k) * pale)
    _tell(&"ground_light", (a[4] as Vector3).lerp(b[4], k))
    _tell(&"haze", (a[5] as Vector4).lerp(b[5], k))

static func _tell(what: StringName, to: Variant) -> void:
    RenderingServer.global_shader_parameter_set(what, to)

# How a picture of the sky has to lie: see world/shaders/above.gdshaderinc.
func _fit(picture: String, sun: Vector3, moon: Vector3) -> Vector4:
    var way := moon if picture == "night" else sun
    var stood: float = PICTURES[picture][0]
    var up := stood if stood < 25. else clampf(high(way), stood * .6, stood * 1.45)
    return Vector4(.5 - atan2(way.x, -way.z) / TAU, up / 90., stood / 90., PICTURES[picture][1])

func _pictures(a: String, b: String, next: String) -> void:
    var path_ := func(name_: String) -> String: return "res://world/sky/%s.webp" % name_
    var had := pictures
    pictures = {}
    for name_: String in [a, b]:
        if had.has(name_):
            pictures[name_] = had[name_]
        elif ResourceLoader.load_threaded_get_status(path_.call(name_)) == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
            pictures[name_] = load(path_.call(name_))
        else:
            pictures[name_] = ResourceLoader.load_threaded_get(path_.call(name_))
    _tell(&"sky_a", pictures[a])
    _tell(&"sky_b", pictures[b])
    if not pictures.has(next):
        ResourceLoader.load_threaded_request(path_.call(next))

# Birds and wind by day, crickets by night, and little of either indoors.
func _sound(delta: float) -> void:
    var quiet := -16. if world.indoors else 0.
    var step := delta * 40.
    forest.volume_db = move_toward(forest.volume_db, -14. + quiet + linear_to_db(maxf(1. - dark * .86, .001)), step)
    if night:
        night.volume_db = move_toward(night.volume_db, -15. + quiet + linear_to_db(maxf(dark, .001)), step)

# A card for every star, all in one draw.
func _stars() -> void:
    var list: Array = (load("res://world/sky/stars.json") as JSON).data
    var n := list.size() / 7
    var at := PackedVector3Array()
    var uv := PackedVector2Array()
    var wide := PackedVector2Array()
    var colour := PackedColorArray()
    var index := PackedInt32Array()
    for i in n:
        var s := list.slice(i * 7, i * 7 + 7)
        for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
            at.append(Vector3(s[0], s[1], s[2]))
            uv.append(corner)
            wide.append(Vector2(s[3], i))
            colour.append(Color(s[4], s[5], s[6]) * .6) # a colour in a mesh goes no higher than 1
        index.append_array([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3])
    var a := []
    a.resize(Mesh.ARRAY_MAX)
    a[Mesh.ARRAY_VERTEX] = at
    a[Mesh.ARRAY_TEX_UV] = uv
    a[Mesh.ARRAY_TEX_UV2] = wide
    a[Mesh.ARRAY_COLOR] = colour
    a[Mesh.ARRAY_INDEX] = index
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
    var paint := ShaderMaterial.new()
    paint.shader = preload("shaders/stars.gdshader")
    paint.render_priority = -100
    stars = MeshInstance3D.new()
    stars.mesh = mesh
    stars.material_override = paint
    stars.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    stars.custom_aabb = AABB(Vector3.ONE * -4000., Vector3.ONE * 8000.)
    add_child(stars)
