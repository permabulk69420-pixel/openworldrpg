extends RefCounted
## The map. It is blank but for the mountains until you have been somewhere. tools/book_map.py draws it from the same plans
## the world is built from.

const Pen := preload("pen.gd")
const STEP := 4. # metres to a dot of what is remembered
const SEES := 54. # how far around you gets drawn in

var book: Node3D
var where: Dictionary # where the world lies on each page
var land: Rect2
var image: Image
var been: ImageTexture
var last := Vector2.INF
var looks: Array[ShaderMaterial] = []

func _init(for_: Node3D) -> void:
    book = for_
    where = JSON.parse_string(FileAccess.get_file_as_string("res://book/map.json"))
    var far: Node3D = book.world.far
    var region: Rect2i = far.get_meta("region")
    var size: float = far.get_meta("chunk")
    land = Rect2(Vector2(region.position) * size, Vector2(region.size) * size)
    image = Image.create_empty(int(land.size.x / STEP), int(land.size.y / STEP), false, Image.FORMAT_L8)
    been = ImageTexture.create_from_image(image)
    for page in ["valley", "town"]:
        var w: Dictionary = where[page]
        var m := ShaderMaterial.new()
        m.shader = preload("map.gdshader")
        m.set_shader_parameter("known", load("res://book/%s_known.webp" % page))
        m.set_shader_parameter("been", been)
        # The page's 0 to 1 onto the remembered world's.
        var one := Vector2(1200., 1600.) / float(w.scale) / land.size
        var from := (Vector2(w.corner[0], w.corner[1]) - Vector2(w.box[0], w.box[1]) / float(w.scale) - land.position) / land.size
        m.set_shader_parameter("onto", Vector4(from.x, from.y, one.x, one.y))
        looks.append(m)

## Remember what can be seen from here.
func look_about(p: Vector3) -> void:
    var at := Vector2(p.x, p.z)
    if at.distance_to(last) < 3.:
        return
    last = at
    var c := (at - land.position) / STEP
    var r := SEES / STEP
    for y in range(maxi(0, floori(c.y - r)), mini(image.get_height(), ceili(c.y + r) + 1)):
        for x in range(maxi(0, floori(c.x - r)), mini(image.get_width(), ceili(c.x + r) + 1)):
            var much := smoothstep(r, r * .45, c.distance_to(Vector2(x + .5, y + .5)))
            if much > image.get_pixel(x, y).r:
                image.set_pixel(x, y, Color(much, much, much))
    been.update(image)

func known(x: float, z: float) -> bool:
    var p := (Vector2(x, z) - land.position) / STEP
    return image.get_pixel(clampi(int(p.x), 0, image.get_width() - 1), clampi(int(p.y), 0, image.get_height() - 1)).r > .7

func open(left: SubViewport, right: SubViewport) -> void:
    left.set_page(load("res://book/valley.webp"), looks[0], _write.bind("valley"))
    right.set_page(load("res://book/town.webp"), looks[1], _write.bind("town"))

func _write(c: Control, page: String) -> void:
    var w: Dictionary = where[page]
    var box := Rect2(w.box[0], w.box[1], w.box[2], w.box[3])
    var spot := func(x: float, z: float) -> Vector2: return box.position + Vector2(x - w.corner[0], z - w.corner[1]) * float(w.scale)
    for n: Dictionary in w.names:
        if known(n.seen[0], n.seen[1]):
            Pen.write(c, spot.call(n.at[0], n.at[1]), n.name, "ital" if n.name in ["Forest", "Glade", "Lake"] else "bold", int(n.size), Pen.RED if n.red else Pen.INK, 0. if n.run == "l" else .5, 14)
    var here: Transform3D = book.standing()
    var at: Vector2 = spot.call(here.origin.x, here.origin.z)
    if not box.grow(-14.).has_point(at):
        return
    var r := 17. if page == "valley" else 22.
    var turn := Transform2D(atan2(-here.basis.z.x, here.basis.z.z), at)
    var arrow := turn * PackedVector2Array([Vector2(0, -1.35 * r), Vector2(.86 * r, .9 * r), Vector2(0, .42 * r), Vector2(-.86 * r, .9 * r), Vector2(0, -1.35 * r), Vector2(.86 * r, .9 * r)])
    c.draw_polyline(arrow, Pen.INK, r * .56, true)
    c.draw_polyline(arrow, Pen.GOLD, r * .38, true)
    # In two halves: it has a notch.
    c.draw_colored_polygon(PackedVector2Array([arrow[0], arrow[1], arrow[2]]), Color(Pen.RED, 1.))
    c.draw_colored_polygon(PackedVector2Array([arrow[0], arrow[2], arrow[3]]), Color(Pen.RED, 1.))
    c.draw_polyline(arrow, Pen.INK, 1.7, true)

# Nothing on it to press yet.
func spot(_side: int, _at: Vector2) -> Variant:
    return null

func hover(_side: int, _spot: Variant) -> void:
    pass

func press(_side: int, _spot: Variant) -> void:
    pass

func refresh() -> void:
    pass

func close() -> void:
    pass
