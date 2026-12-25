extends MeshInstance3D
## Shield origin at the oak board, outward face -Z. The grip is 8 cm behind it.
const IRON := Color(.28, .284, .29)
const BRASS := Color(.69, .49, .23)
const OAK := Color(.54, .32, .16)
var tool := SurfaceTool.new()

func _ready() -> void:
    tool.begin(Mesh.PRIMITIVE_TRIANGLES)
    _turn([Vector2(0., -.106), Vector2(.042, -.097), Vector2(.073, -.068),
        Vector2(.088, -.032), Vector2(.1, -.023), Vector2(.127, -.023),
        Vector2(.129, -.011)], IRON)
    _turn([Vector2(.077, -.012), Vector2(.317, -.012), Vector2(.317, .012), Vector2(.077, .012)], OAK)
    _turn([Vector2(.289, -.012), Vector2(.291, -.019), Vector2(.317, -.019),
        Vector2(.326, -.01), Vector2(.326, .01), Vector2(.317, .019),
        Vector2(.291, .019), Vector2(.289, .012)], IRON)
    _turn([Vector2(.093, .012), Vector2(.084, .02), Vector2(.072, .018),
        Vector2(.067, .011), Vector2(.067, -.032), Vector2(0., -.077)], IRON)
    for ring: Vector2 in [Vector2(.305, 24), Vector2(.111, 12)]:
        for i in int(ring.y):
            var angle := TAU * i / ring.y
            var offset := Vector3(cos(angle), sin(angle), 0.) * ring.x
            for sign_ in [-1., 1.]:
                var basis_ := Basis(Vector3.UP, PI if sign_ > 0. else 0.)
                var z: float = sign_ * (.018 if ring.x > .2 else .011)
                _turn([Vector2(0., -.011), Vector2(.008, -.007), Vector2(.01, .0)],
                    BRASS, Transform3D(basis_, offset + Vector3.BACK * z), 7)
    for y in [-.117, .117]:
        _turn([Vector2(.02,.012), Vector2(.02,.084), Vector2(.014,.098), Vector2(0.,.098)],
            IRON, Transform3D(Basis.IDENTITY, Vector3.UP * y), 10)
    _turn([Vector2(.016,-.116), Vector2(.021,-.076), Vector2(.019,.08), Vector2(.016,.116)],
        OAK, Transform3D(Basis(Vector3.RIGHT, PI*.5), Vector3.BACK*.08), 12)
    tool.generate_normals()
    tool.index()
    mesh = tool.commit()
    var paint := ShaderMaterial.new()
    paint.shader = preload("shield.gdshader")
    material_override = paint

func _turn(profile: Array, color: Color, pose := Transform3D.IDENTITY, count := 48) -> void:
    for i in count:
        var a := Vector3(cos(TAU*i/count), sin(TAU*i/count), 0.)
        var b := Vector3(cos(TAU*(i+1)/count), sin(TAU*(i+1)/count), 0.)
        for n in range(1, profile.size()):
            var p: Vector2 = profile[n-1]
            var q: Vector2 = profile[n]
            var v := [a*p.x + Vector3.BACK*p.y, a*q.x + Vector3.BACK*q.y,
                b*q.x + Vector3.BACK*q.y, b*p.x + Vector3.BACK*p.y]
            for index in [0, 1, 2, 0, 2, 3]:
                tool.set_color(color)
                tool.set_uv(Vector2(float(color == OAK), float(color == BRASS)))
                tool.add_vertex(pose * v[index])
