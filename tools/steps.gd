extends SceneTree
## Packs what tools/steps.py worked out about the ground, and the music, which is not ours to give away as loose files.
##     godot --headless --xr-mode off --script tools/steps.gd [-- name=file.ogg ...]

func _initialize() -> void:
    var map := Image.load_from_file("res://tools/cache/feet.png")
    map.convert(Image.FORMAT_L8)
    var corner: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tools/cache/feet.json"))
    var ground := Resource.new()
    ground.set_meta("kinds", map.get_data())
    ground.set_meta("wide", map.get_width())
    ground.set_meta("corner", Vector2i(int(corner[0]) * 64, int(corner[1]) * 64))
    ResourceSaver.save(ground, "res://player/steps/ground.res", ResourceSaver.FLAG_COMPRESS)
    for part in OS.get_cmdline_user_args():
        var tune := AudioStreamOggVorbis.load_from_file(part.get_slice("=", 1))
        print(part.get_slice("=", 0), " ", tune.get_length(), " s ", ResourceSaver.save(tune, "res://music/%s.res" % part.get_slice("=", 0)))
    print("PACKED")
    quit()
