extends SceneTree
## Turns what tools/crowd.py wrote into people/crowd/<n>.res. The way to the second pose is in CUSTOM0.

func _initialize() -> void:
    var raw := FileAccess.get_file_as_bytes("res://tools/cache/pack/crowd.bin")
    var info: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tools/cache/pack/crowd.json"))
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://people/crowd"))
    var at := 0
    for i in info.size():
        var n := int(info[i][0])
        var a := []
        a.resize(Mesh.ARRAY_MAX)
        a[Mesh.ARRAY_VERTEX] = raw.slice(at, at + n * 12).to_vector3_array()
        a[Mesh.ARRAY_NORMAL] = raw.slice(at + n * 12, at + n * 24).to_vector3_array()
        a[Mesh.ARRAY_CUSTOM0] = raw.slice(at + n * 24, at + n * 36).to_float32_array()
        a[Mesh.ARRAY_COLOR] = raw.slice(at + n * 36, at + n * 52).to_color_array()
        at += n * 52
        var m := int(info[i][1]) * 3
        a[Mesh.ARRAY_INDEX] = raw.slice(at, at + m * 4).to_int32_array()
        at += m * 4
        var mesh := ArrayMesh.new()
        mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
        ResourceSaver.save(mesh, "res://people/crowd/%d.res" % i, ResourceSaver.FLAG_COMPRESS)
    print("PACKED")
    quit()
