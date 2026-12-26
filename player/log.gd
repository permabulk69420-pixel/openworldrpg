extends Node
## What the game costs, and what of it costs how much, written to a file in the headset's Download folder. It runs while the
## performance panel is open, and the file is finished when that is closed.
## Twice a second there is a line with all the numbers there are. Whoever stands still for a few seconds starts a test: one
## thing after another is left out for a moment, to see what that saves. That happens once in a place.

const EVERY := .5 # seconds between two lines
const LASTS := 5. # opened for less than this, the panel leaves no file
const STILL := 4. # stand for so long and a test begins
const MOVED := .6 # metres that end it
const APART := 30. # and between two places
const SETTLES := .6 # seconds after a change that do not count
const COUNTS := 1.5 # and those that do
const TESTS := ["as it is", "no trees", "no far trees", "no plants", "no rocks logs or stumps", "nothing far off", "no people or animals", "land water and sky only", "most scripts and physics stopped", "half the smoothing", "no smoothing", "strongest foveation", "leaves without wind and torch", "leaves as whole cards", "no SpaceWarp", "as it is again"]
const COUNTED := [Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME, Viewport.RENDER_INFO_OBJECTS_IN_FRAME]
const PLANTS := ["fern", "grass", "turf", "clover", "meadow", "flowers", "wheat", "nettles", "reeds", "cabbage", "herbs", "bush_a"]
const HEAD := ["what", "seconds", "test", "x", "z", "turned", "pitch", "fps", "ms", "worst_ms", "hz", "warp", "draws", "triangles", "objects", "scripts_ms", "physics_steps", "physics_ms_worst", "render_cpu_ms", "render_setup_ms", "chunks", "loading"]

@onready var world: Node3D = get_node("/root/Main/World")
@onready var player: Node3D = get_node("/root/Main/Player")
@onready var head: Node3D = get_node("/root/Main/Player/Origin/Head")
@onready var book: Node3D = get_node("/root/Main/Player/Origin/Book")
var panel: Node # performance.gd, which asks the headset
var file: FileAccess
var failed := false
var early: PackedStringArray = [] # what there was to say before there was a file
var counters: Array[String] = [] # the headset's own
var clock := 0.
var saved := 0.
# Since the last line:
var frames := 0
var took := 0.
var worst := 0.
var scripts := 0. # the same from the first script of a frame to the last
var steps := 0
var sums := {}
var asked := 0
var last := 0
var begun := 0
var where := Vector3.INF # he stands
var stood := 0.
var tested: Array[Vector3] = []
var test := -1
var test_for := 0.
var hidden := {} # what has been left out -> its layers
var painted := {} # materials of leaves -> their own shader
var smooth := Viewport.MSAA_DISABLED
var sharp := 0
var stopped := false

class Last extends Node:
    var log_: Node
    func _process(_delta: float) -> void:
        log_.scripts += (Time.get_ticks_usec() - log_.begun) / 1000.

func _ready() -> void:
    process_mode = PROCESS_MODE_ALWAYS
    process_priority = -10000
    var end := Last.new()
    end.log_ = self
    end.process_priority = 10000
    add_child(end)
    # Asking takes time as well, so only for what says something.
    for path: String in panel.paths:
        if "/app/" in path or "/compositor/gpu" in path or path.ends_with("utilization_average") or path.ends_with("gpu_utilization") or "spacewarp" in path:
            counters.append(path)
    var xr := _xr()
    RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
    _write("Open World RPG %s, %s, Android %s, %s" % [ProjectSettings.get_setting("application/config/version", "?"), OS.get_model_name(), OS.get_version(), RenderingServer.get_video_adapter_name()])
    _write("eye %s, smoothing %d, foveation %s, physics steps %d a second, day %.1f h" % [xr.get_render_target_size() if xr else Vector2(get_viewport().size), get_viewport().msaa_3d, xr.foveation_level if xr else "none", Engine.physics_ticks_per_second, world.hour])
    _write(",".join(HEAD) + "," + ",".join(counters.map(func(p: String) -> String: return p.trim_prefix("/perfmetrics_meta/"))))
    if xr:
        xr.cpu_level_changed.connect(_event.bind("CPU level"))
        xr.gpu_level_changed.connect(_event.bind("GPU level"))
        xr.refresh_rate_changed.connect(func(hz: float) -> void: _write("! %.1f s: screen at %.0f Hz" % [clock, hz]))
    last = Time.get_ticks_usec()
    where = player.global_position

func _exit_tree() -> void:
    _stop()
    RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), false)
    if file:
        file.close()

func _xr() -> OpenXRInterface:
    var xr := XRServer.find_interface("OpenXR") as OpenXRInterface
    return xr if xr and xr.is_initialized() else null

func _event(part: int, from: int, to: int, what: String) -> void:
    _write("! %.1f s: %s of part %d from %d to %d" % [clock, what, part, from, to])

func _write(line: String) -> void:
    if file:
        file.store_line(line)
    elif not failed:
        early.append(line)

func _open() -> void:
    var called := "openworldrpg-log-%s.txt" % Time.get_datetime_string_from_system().replace(":", "-")
    for folder: String in [OS.get_system_dir(OS.SYSTEM_DIR_DOWNLOADS), OS.get_system_dir(OS.SYSTEM_DIR_DOWNLOADS, false), OS.get_user_data_dir()]:
        file = FileAccess.open(folder.path_join(called), FileAccess.WRITE) if folder else null
        if file:
            break
    failed = file == null
    for line in early:
        _write(line)
    early.clear()

## What the panel says about it.
func says() -> String:
    if failed:
        return "NO FILE COULD BE MADE FOR THE LOG"
    if test >= 0:
        return "TEST %d OF %d · STAND STILL AND KEEP LOOKING THE SAME WAY" % [test + 1, TESTS.size()]
    if _done_here():
        return "LOGGING · THIS PLACE IS DONE, WALK ON"
    return "LOGGING · STAND STILL FOR A TEST"

func _done_here() -> bool:
    return tested.any(func(p: Vector3) -> bool: return p.distance_to(player.global_position) < APART)

func _physics_process(_delta: float) -> void:
    steps += 1

func _process(_delta: float) -> void:
    var now := Time.get_ticks_usec()
    var ms := (now - last) / 1000.
    last = now
    begun = now
    clock += ms / 1000.
    frames += 1
    took += ms
    worst = maxf(worst, ms)
    if frames % 9 == 1:
        _ask()
    if not file and not failed and clock > LASTS:
        _open()
    if player.global_position.distance_to(where) > (MOVED if test >= 0 else .15):
        where = player.global_position
        stood = 0.
        if test >= 0:
            _write("! %.1f s: he walked, the test ends" % clock)
            _stop()
    stood += ms / 1000.
    if test >= 0:
        test_for += ms / 1000.
        if book.opened:
            _stop()
        elif test_for - ms / 1000. < SETTLES and test_for >= SETTLES:
            _begin()
        elif test_for >= SETTLES + COUNTS:
            _line("test", TESTS[test])
            _undo()
            test += 1
            test_for = 0.
            if test >= TESTS.size():
                _stop()
            else:
                _do(TESTS[test])
        return
    if took >= EVERY * 1000.:
        _line("walk", "")
    if stood > STILL and file and not _done_here() and not get_tree().paused and not world.indoors and world.settled():
        tested.append(player.global_position)
        test = 0
        test_for = 0.

func _begin() -> void:
    frames = 0
    took = 0.
    worst = 0.
    scripts = 0.
    steps = 0
    sums.clear()
    asked = 0

func _ask() -> void:
    asked += 1
    for kind: int in COUNTED:
        sums[kind] = sums.get(kind, 0) + get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, kind) + get_viewport().get_render_info(Viewport.RENDER_INFO_TYPE_SHADOW, kind)
    if panel.meter:
        for path in counters:
            var said: Dictionary = panel.meter.query_performance_metrics_counter(path)
            sums[path] = sums.get(path, 0.) + float(said.get("float_value", said.get("uint_value", 0.)))

func _line(what: String, which: String) -> void:
    var view := get_viewport()
    var id := view.get_viewport_rid()
    var n := maxi(frames, 1)
    var drawn := func(kind: int) -> int: return sums.get(kind, 0) / maxi(asked, 1)
    var xr := _xr()
    var p := player.global_position
    var row := [what, "%.1f" % clock, which, "%.0f" % p.x, "%.0f" % p.z, "%.0f" % rad_to_deg(head.global_rotation.y), "%.0f" % rad_to_deg(head.global_rotation.x),
        "%.1f" % (1000. * n / maxf(took, .001)), "%.1f" % (took / n), "%.0f" % worst, "%.0f" % (xr.display_refresh_rate if xr else 0.), int(panel._warping()),
        drawn.call(Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME), drawn.call(Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME), drawn.call(Viewport.RENDER_INFO_OBJECTS_IN_FRAME),
        "%.2f" % (scripts / n), "%.2f" % (float(steps) / n), "%.2f" % (Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.),
        "%.2f" % RenderingServer.viewport_get_measured_render_time_cpu(id), "%.2f" % RenderingServer.get_frame_setup_time_cpu(),
        world.loaded(), int(not world.settled())]
    for path in counters:
        row.append("%.2f" % (sums.get(path, 0.) / maxi(asked, 1)))
    _write(",".join(row.map(func(x: Variant) -> String: return str(x))))
    _begin()
    if file and clock - saved > 2.:
        saved = clock
        file.flush()

# ------------------------------------------------------------------ leaving things out

func _do(what: String) -> void:
    var xr := _xr()
    match what:
        "most scripts and physics stopped":
            stopped = true
            get_tree().paused = true
        "half the smoothing", "no smoothing":
            smooth = get_viewport().msaa_3d
            get_viewport().msaa_3d = Viewport.MSAA_2X if what.begins_with("half") else Viewport.MSAA_DISABLED
        "leaves without wind and torch", "leaves as whole cards":
            for g: MultiMeshInstance3D in world.growth.all:
                for i in g.multimesh.mesh.get_surface_count():
                    var m := g.multimesh.mesh.surface_get_material(i) as ShaderMaterial
                    if m and not painted.has(m) and m.shader.resource_path.get_file().begins_with("leaf"):
                        painted[m] = m.shader
            for m: ShaderMaterial in painted:
                m.shader = load("res://world/shaders/leaf_far.gdshader" if what.ends_with("torch") else "res://world/shaders/leaf_solid.gdshader")
        "strongest foveation":
            if xr:
                sharp = xr.foveation_level
                xr.foveation_level = 3
        "no SpaceWarp":
            _warp(false)
        "as it is", "as it is again":
            pass
        _:
            _hide(what)

func _undo() -> void:
    if test < 0 or test >= TESTS.size():
        return
    match TESTS[test]:
        "most scripts and physics stopped":
            if stopped and not book.opened:
                get_tree().paused = false
            stopped = false
        "half the smoothing", "no smoothing":
            get_viewport().msaa_3d = smooth
        "leaves without wind and torch", "leaves as whole cards":
            for m: ShaderMaterial in painted:
                m.shader = painted[m]
            painted.clear()
        "strongest foveation":
            if _xr():
                _xr().foveation_level = sharp
        "no SpaceWarp":
            _warp(player.warp)
    for g: Variant in hidden:
        if is_instance_valid(g):
            g.layers = hidden[g]
    hidden.clear()

func _stop() -> void:
    _undo()
    test = -1
    stood = 0.
    _begin()

func _warp(on: bool) -> void:
    if Engine.has_singleton(&"OpenXRFbSpaceWarpExtension"):
        Engine.get_singleton(&"OpenXRFbSpaceWarpExtension").set_space_warp_enabled(on)

func _hide(what: String) -> void:
    var near := {}
    var mid := {}
    for c: Object in world.chunks.values():
        if c.near:
            near[c.near] = true
        if c.mid:
            mid[c.mid] = true
    for g: GeometryInstance3D in get_node("/root/Main").find_children("*", "GeometryInstance3D", true, false):
        if player.is_ancestor_of(g) or not g.layers:
            continue
        var grown: bool = g.get_parent() == world.growth
        var file: String = g.multimesh.mesh.resource_path.get_file() if grown else ""
        var close: bool = near.has(g.get_parent()) or file.ends_with("LOD0.res") or file.ends_with("LOD1.res")
        var land: bool = close or grown or mid.has(g.get_parent()) or world.far.is_ancestor_of(g)
        var kind := _kind(g) if land else "moving"
        var out := false
        match what:
            "no trees":
                out = kind == "trees"
            "no far trees":
                out = kind == "far trees"
            "no plants":
                out = kind == "plants"
            "no rocks logs or stumps":
                out = kind == "rocks"
            "nothing far off":
                out = land and not close
            "no people or animals":
                out = kind == "moving"
            "land water and sky only":
                out = kind != "land"
        if out:
            hidden[g] = g.layers
            g.layers = 0

func _kind(g: GeometryInstance3D) -> String:
    var paints := [g.material_override]
    var mesh: Mesh = g.mesh if g is MeshInstance3D else (g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null)
    if mesh:
        for i in mesh.get_surface_count():
            paints.append(mesh.surface_get_material(i))
    var by := paints.filter(func(m: Material) -> bool: return m is ShaderMaterial and m.shader != null).map(func(m: ShaderMaterial) -> String: return m.shader.resource_path.get_file().get_basename())
    if by.any(func(n: String) -> bool: return n.begins_with("leaf")):
        return "plants" if PLANTS.any(func(p: String) -> bool: return String(g.name).begins_with(p)) else "trees"
    for name_: String in by:
        if name_ == "far_tree":
            return "far trees"
        if name_.begins_with("solid"):
            return "rocks"
        if name_.begins_with("ground") or name_ in ["land", "hills", "water", "lake"]:
            return "land"
        if name_.begins_with("town") or name_.begins_with("fence"):
            return "town"
    return "rest"
