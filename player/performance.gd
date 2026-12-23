extends MeshInstance3D
## A single stereo-safe panel, redrawn twice a second only while visible.
## The timestamp interval measures delivered app frames, not GPU duration.

const SIZE := Vector2i(1296, 150)
const PERIOD_USEC := 500000
@onready var world: Node = get_node("/root/Main/World")
var display: SubViewport
var canvas: Control
var start_usec: int
var start_frames: int
var values: Array[String] = []

func _ready() -> void:
    hide()
    set_process(false)
    var left: XRController3D = get_node("../../Left")
    left.button_pressed.connect(_button_pressed)

func _button_pressed(button: StringName) -> void:
    if button == &"by_button":
        toggle()

func _unhandled_key_input(event: InputEvent) -> void:
    if event is InputEventKey and event.keycode == KEY_F3 and event.pressed and not event.echo:
        toggle()
        get_viewport().set_input_as_handled()

func _build_panel() -> void:
    display = SubViewport.new()
    display.size = SIZE
    display.disable_3d = true
    display.transparent_bg = true
    display.render_target_update_mode = SubViewport.UPDATE_DISABLED
    add_child(display)
    canvas = Control.new()
    canvas.size = SIZE
    display.add_child(canvas)
    canvas.draw.connect(_draw_readout)

    var material := StandardMaterial3D.new()
    material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    material.no_depth_test = true
    material.render_priority = 126
    material.disable_fog = true
    material.albedo_texture = display.get_texture()
    material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
    var panel := QuadMesh.new()
    panel.size = Vector2(SIZE) * .00070
    panel.material = material
    mesh = panel
    cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func toggle() -> void:
    if visible:
        hide()
        set_process(false)
        display.render_target_update_mode = SubViewport.UPDATE_DISABLED
        return
    if not display:
        _build_panel()
    start_usec = Time.get_ticks_usec()
    start_frames = Engine.get_frames_drawn()
    _sample(Engine.get_frames_per_second())
    show()
    set_process(true)

func _process(_delta: float) -> void:
    var now := Time.get_ticks_usec()
    var elapsed := now - start_usec
    if elapsed < PERIOD_USEC:
        return
    var frames := Engine.get_frames_drawn()
    _sample((frames - start_frames) * 1000000. / elapsed)
    start_usec = now
    start_frames = frames

func _sample(fps: float) -> void:
    # This scene submits triangle lists. Count the main viewport's visible
    # and shadow passes, skipping the 2D text viewport.
    var view := get_viewport()
    var tris := 0
    var calls := 0
    for pass_type in [Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_TYPE_SHADOW]:
        tris += view.get_render_info(pass_type, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME)
        calls += view.get_render_info(pass_type, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)
    var count := str(tris)
    for pos in range(count.length()-3, 0, -3):
        count = count.insert(pos, ",")
    values = ["%.1f" % fps, "%.1f" % (1000. / fps) if fps > 0. else "–", count, str(calls), str(world.loaded()), "ON" if _warping() else "OFF"]
    canvas.queue_redraw()
    display.render_target_update_mode = SubViewport.UPDATE_ONCE

## With SpaceWarp the game draws every other frame and the headset makes the ones between, so half the usual rate is right.
func _warping() -> bool:
    var warp := Engine.get_singleton(&"OpenXRFbSpaceWarpExtension") if Engine.has_singleton(&"OpenXRFbSpaceWarpExtension") else null
    return warp != null and warp.is_enabled()

func _draw_readout() -> void:
    var plate := StyleBoxFlat.new()
    plate.bg_color = Color("0e1519f1")
    plate.border_color = Color("716043")
    plate.set_border_width_all(2)
    plate.set_corner_radius_all(16)
    canvas.draw_style_box(plate, Rect2(Vector2.ZERO, Vector2(SIZE)))
    var labels := ["FPS", "MS / FRAME", "TRIANGLES", "DRAW CALLS", "CHUNKS", "SPACEWARP"]
    var bounds := [0, 174, 392, 674, 896, 1096, SIZE.x]
    var font := ThemeDB.fallback_font
    for i in labels.size():
        var x: int = bounds[i]
        var w: int = bounds[i + 1] - x
        if i:
            canvas.draw_line(Vector2(x,30), Vector2(x,120), Color("47443b"), 2.)
        canvas.draw_string(font, Vector2(x,49),labels[i],HORIZONTAL_ALIGNMENT_CENTER,w,26,Color("dfbd80"))
        canvas.draw_string(font, Vector2(x,112),values[i],HORIZONTAL_ALIGNMENT_CENTER,w,46,Color("f9f6e9"))
