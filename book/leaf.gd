extends SubViewport
## One of the two open pages: what is painted on it, the shadow of what hangs over it, and what is written on top.

const SIZE := Vector2i(1200, 1600)
var ground := TextureRect.new()
var cast := ColorRect.new()
var ink := Control.new()
var writer: Callable

func _init() -> void:
    size = SIZE
    disable_3d = true
    render_target_update_mode = UPDATE_DISABLED
    for c: Control in [ground, cast, ink]:
        c.size = SIZE
        add_child(c)
    var shadow := ShaderMaterial.new()
    shadow.shader = preload("cast.gdshader")
    cast.material = shadow
    cast.visible = false
    ink.draw.connect(func():
        if writer.is_valid():
            writer.call(ink))

func set_page(painted: Texture2D, look: Material, writes: Callable) -> void:
    ground.texture = painted
    ground.material = look
    writer = writes
    cast.visible = false
    ink.queue_redraw()
