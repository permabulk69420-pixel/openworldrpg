extends SceneTree
## Looks where in the two towns there is room for somebody to walk, for people who have to get somewhere in a hurry. Writes
## people/ways_brodek.res and people/ways_hill.res. Again after anything has been built or moved:
##     godot --headless --xr-mode off --script tools/ways.gd [-- brodek hill]

const Ways := preload("res://people/ways.gd")
const TOWNS := {"brodek": Rect2(-176, 268, 224, 316), "hill": Rect2(8, 1384, 152, 156)}
const STEP := .8
const PATCH := 32. # metres that are looked at from one place

func _initialize() -> void:
    go.call_deferred()

func go() -> void:
    RenderingServer.render_loop_enabled = false
    var main: Node3D = load("res://main.tscn").instantiate()
    main.get_node("Opening").set_script(null)
    root.add_child(main)
    await process_frame
    await process_frame
    var world: Node3D = main.get_node("World")
    var player: CharacterBody3D = main.get_node("Player")
    player.set_physics_process(false)
    var space := main.get_world_3d().direct_space_state
    var want := Array(OS.get_cmdline_user_args())
    for town: String in TOWNS:
        if want and not town in want:
            continue
        var r: Rect2 = TOWNS[town]
        var size := Vector2i((r.size / STEP).round())
        var full := PackedByteArray()
        full.resize(size.x * size.y)
        full.fill(1)
        var shape := CapsuleShape3D.new()
        shape.radius = .30
        shape.height = 1.5
        var q := PhysicsShapeQueryParameters3D.new()
        q.shape = shape
        q.collision_mask = 9
        for px in ceili(r.size.x / PATCH):
            for pz in ceili(r.size.y / PATCH):
                var mid := r.position + (Vector2(px, pz) + Vector2(.5, .5)) * PATCH
                player.global_position = Vector3(mid.x, 0, mid.y)
                var since := Time.get_ticks_msec()
                while Time.get_ticks_msec() - since < 700 or not world.settled() or is_nan(world.height_at(mid.x, mid.y)):
                    await process_frame
                    if Time.get_ticks_msec() - since > 20000:
                        break
                player.global_position.y = world.height_at(mid.x, mid.y) + 60.
                await physics_frame
                await physics_frame
                var skip: Array[RID] = [player.get_rid()]
                for who: Node in main.get_node("People").get_children() + get_nodes_in_group(&"beast") + get_nodes_in_group(&"fighters"):
                    if who.get("solid"):
                        skip.append(who.solid.get_rid())
                q.exclude = skip
                for i in range(maxi(0, floori(px * PATCH / STEP)), mini(size.x, ceili((px + 1) * PATCH / STEP))):
                    for j in range(maxi(0, floori(pz * PATCH / STEP)), mini(size.y, ceili((pz + 1) * PATCH / STEP))):
                        var p := r.position + (Vector2(i, j) + Vector2(.5, .5)) * STEP
                        var y: float = world.floor_at(p.x, p.y)
                        if is_nan(y) or world.wet(p.x, p.y) and is_nan(world.deck_at(p.x, p.y)):
                            continue
                        q.transform = Transform3D(Basis.IDENTITY, Vector3(p.x, y + .30 + .75, p.y))
                        full[j * size.x + i] = 0 if space.intersect_shape(q, 1).is_empty() else 1
        var ways := Ways.new()
        ways.from = r.position
        ways.step = STEP
        ways.size = size
        var runs := PackedInt32Array()
        for j in size.y:
            var start := -1
            for i in size.x + 1:
                var on := i < size.x and full[j * size.x + i] == 1
                if on and start < 0:
                    start = i
                elif not on and start >= 0:
                    runs.append_array([j, start, i - start])
                    start = -1
        ways.runs = runs
        ResourceSaver.save(ways, "res://people/ways_%s.res" % town, ResourceSaver.FLAG_COMPRESS)
        var image := Image.create(size.x, size.y, false, Image.FORMAT_L8)
        for j in size.y:
            for i in size.x:
                image.set_pixel(i, j, Color.BLACK if full[j * size.x + i] else Color.WHITE)
        image.save_png("/tmp/ways_%s.png" % town)
        print("WAYS ", town, " ", size, " free ", full.count(0), " runs ", runs.size() / 3)
    quit()
