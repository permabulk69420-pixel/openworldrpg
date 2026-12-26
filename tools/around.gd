extends SceneTree
## Sees a room from its middle, once by day and once by night, for what shines in it to show: world/rooms/<name>_day.webp and
## _night.webp. Needs a screen.   xvfb-run godot --xr-mode off --rendering-driver opengl3 --script tools/around.gd -- inn
## After it: tools/textures.py, --import, and tools/rooms.gd again.

const WIDE := 256
const WAYS := [[Vector3.RIGHT, Vector3.DOWN], [Vector3.LEFT, Vector3.DOWN], [Vector3.UP, Vector3.BACK], [Vector3.DOWN, Vector3.FORWARD], [Vector3.BACK, Vector3.DOWN], [Vector3.FORWARD, Vector3.DOWN]]

func _initialize() -> void:
    _go.call_deferred()

func _go() -> void:
    var pane := SubViewport.new()
    pane.size = Vector2i(WIDE, WIDE)
    pane.own_world_3d = false
    pane.msaa_3d = Viewport.MSAA_4X
    pane.render_target_update_mode = SubViewport.UPDATE_ALWAYS
    root.add_child(pane)
    var eye := Camera3D.new()
    eye.fov = 90.
    eye.near = .05
    pane.add_child(eye)
    eye.current = true
    for name_ in OS.get_cmdline_user_args():
        var room: Node3D = load("res://world/rooms/%s.scn" % name_).instantiate()
        root.add_child(room)
        room.enter(eye)
        var from: Array = room.places.around[0]
        for when in 2:
            room.night = when
            RenderingServer.global_shader_parameter_set(&"lamps_now", float(when))
            var faces: Array[Image] = []
            for w: Array in WAYS:
                # A cube's pictures are seen from inside, with their top row first.
                eye.global_transform = Transform3D(Basis((w[0] as Vector3).cross(-w[1]).normalized(), -w[1], -w[0]), Vector3(from[0], from[1], from[2]))
                for i in 3:
                    await process_frame
                await RenderingServer.frame_post_draw
                var im := pane.get_texture().get_image()
                im.convert(Image.FORMAT_RGB8)
                im.flip_x()
                faces.append(im)
            # Six in a row, for the importer to make a cube of. (A Cubemap saved from here comes out wrong.)
            var row := Image.create_empty(WIDE * 6, WIDE, false, Image.FORMAT_RGB8)
            for i in 6:
                row.blit_rect(faces[i], Rect2i(0, 0, WIDE, WIDE), Vector2i(WIDE * i, 0))
            print(name_, " ", ["day", "night"][when], " ", row.save_webp("res://world/rooms/%s_%s.webp" % [name_, ["day", "night"][when]], true, .92))
            if OS.get_environment("SHOW"):
                for i in 6:
                    faces[i].save_jpg("/tmp/face_%d_%d.jpg" % [when, i])
        room.free()
    quit()
