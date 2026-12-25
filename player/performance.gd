extends MeshInstance3D
## A single stereo-safe panel, redrawn twice a second only while visible.
## FPS counts delivered app frames. SLOWEST is the longest there has been between two of them since the last look. GPU and
## CPU are what the headset says a frame took, out of what there is for one. While it is open, log.gd writes it all down.

const SIZE := Vector2i(1296, 352)
# What stands in each row, and how wide.
const ROWS := [["FPS", 200., "SLOWEST MS", 256., "GPU MS", 420., "CPU MS", 420.], ["TRIANGLES", 340., "DRAW CALLS", 256., "CHUNKS", 220., "SPACEWARP", 260., "SCREEN HZ", 220.]]
const PERIOD_USEC := 500000
@onready var world: Node = get_node("/root/Main/World")
var display: SubViewport
var canvas: Control
var start_usec: int
var last_usec: int
var start_frames: int
var values: Array[String] = []
var slowest := 0.
var meter: Object # the headset's own numbers
var paths := []
var keeps: Node # log.gd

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
        keeps.queue_free()
        keeps = null
        _measure(false)
        return
    if not display:
        _build_panel()
    _measure(true)
    keeps = preload("log.gd").new()
    keeps.panel = self
    get_node("/root/Main").add_child(keeps)
    start_usec = Time.get_ticks_usec()
    last_usec = start_usec
    start_frames = Engine.get_frames_drawn()
    _sample(Engine.get_frames_per_second())
    show()
    set_process(true)

func _process(_delta: float) -> void:
    var now := Time.get_ticks_usec()
    slowest = maxf(slowest, (now - last_usec) / 1000.)
    last_usec = now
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
    var xr := XRServer.find_interface("OpenXR") as OpenXRInterface
    var hz: float = xr.display_refresh_rate if xr and xr.is_initialized() else 0.
    var warp := _warping()
    var room := 1000. / (hz / 2. if warp else hz) if hz > 0. else 0.
    var gpu := _told("app/gpu_frametime")
    var cpu := _told("app/cpu_frametime")
    values = ["%.1f" % fps, "%.0f" % slowest, _of(gpu, room), _of(cpu, room), count, str(calls),
        str(world.loaded()), "ON" if warp else "OFF", "%.0f" % hz if hz > 0. else "–"]
    slowest = 0.
    canvas.queue_redraw()
    display.render_target_update_mode = SubViewport.UPDATE_ONCE

## Milliseconds out of those there are.
func _of(took: float, room: float) -> String:
    if took < 0.:
        return "–"
    return "%.1f / %.1f" % [took, room] if room > 0. else "%.1f" % took

## What the headset itself has measured, or less than nothing if it does not say.
func _told(what: String) -> float:
    if not meter:
        return -1.
    for path: String in paths:
        if path.ends_with(what):
            var said: Dictionary = meter.query_performance_metrics_counter(path)
            return said.get("float_value", said.get("uint_value", -1.))
    return -1.

func _measure(on: bool) -> void:
    if not meter and Engine.has_singleton(&"OpenXRVendorPerformanceMetrics"):
        meter = Engine.get_singleton(&"OpenXRVendorPerformanceMetrics")
    if meter:
        meter.capture_performance_metrics = on
        paths = meter.get_performance_metrics_counter_paths()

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
    var font := ThemeDB.fallback_font
    var at := 0
    for row: Array in ROWS:
        var y := ROWS.find(row) * 142.
        var x := 0.
        for i in range(0, row.size(), 2):
            var w: float = row[i + 1]
            if i:
                canvas.draw_line(Vector2(x, y + 30), Vector2(x, y + 120), Color("47443b"), 2.)
            canvas.draw_string(font, Vector2(x, y + 49), row[i], HORIZONTAL_ALIGNMENT_CENTER, w, 26, Color("dfbd80"))
            canvas.draw_string(font, Vector2(x, y + 112), values[at], HORIZONTAL_ALIGNMENT_CENTER, w, 46, Color("f9f6e9"))
            x += w
            at += 1
    canvas.draw_line(Vector2(30, 290), Vector2(SIZE.x - 30, 290), Color("47443b"), 2.)
    canvas.draw_string(font, Vector2(0, 330), keeps.says() if keeps else "", HORIZONTAL_ALIGNMENT_CENTER, SIZE.x, 28, Color("dfbd80"))
