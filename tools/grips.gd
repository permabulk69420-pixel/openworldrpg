extends SceneTree
## Writes down the hands' meshes, bones and finger poses for tools/grips.py, which works out how they hold things.
func arr(b: Basis, o: Vector3): return [b.x.x,b.y.x,b.z.x,o.x, b.x.y,b.y.y,b.z.y,o.y, b.x.z,b.y.z,b.z.z,o.z]
func _initialize(): go.call_deferred()
func go():
    var out := {}
    for i in 2:
        var h = load("res://player/hand.gd").new(); root.add_child(h); h.setup(i); await process_frame
        var s: Skeleton3D = h.skeleton; var d := {}
        var into: Transform3D = h.global_transform.affine_inverse() * s.global_transform
        d.into = arr(into.basis, into.origin)
        d.bones = []
        for b in s.get_bone_count(): 
            var r := s.get_bone_rest(b); var p := s.get_bone_pose(b)
            d.bones.append({"name": s.get_bone_name(b), "parent": s.get_bone_parent(b), "rest": arr(r.basis, r.origin), "pose": arr(p.basis, p.origin)})
        d.joints = {}
        for j in h.joints: d.joints[j.key] = {"bone": j.bone, "finger": j.finger, "q": [[j.relaxed.x,j.relaxed.y,j.relaxed.z,j.relaxed.w],[j.curled.x,j.curled.y,j.curled.z,j.curled.w],[j.closed.x,j.closed.y,j.closed.z,j.closed.w]]}
        var mi: MeshInstance3D = s.find_children("*","MeshInstance3D",false)[0]; var a := mi.mesh.surface_get_arrays(0)
        d.verts = []; for v: Vector3 in a[Mesh.ARRAY_VERTEX]: d.verts.append_array([v.x,v.y,v.z])
        d.bidx = Array(a[Mesh.ARRAY_BONES]); d.w = Array(a[Mesh.ARRAY_WEIGHTS]); d.index = Array(a[Mesh.ARRAY_INDEX])
        d.binds = []
        for k in mi.skin.get_bind_count():
            var bp := mi.skin.get_bind_pose(k); var bi := mi.skin.get_bind_bone(k); if bi < 0: bi = s.find_bone(mi.skin.get_bind_name(k))
            d.binds.append([bi, arr(bp.basis, bp.origin)])
        d.mesh_at = arr(mi.transform.basis, mi.transform.origin)
        out[["left","right"][i]] = d
    var f := FileAccess.open("res://tools/cache/hands.json", FileAccess.WRITE); f.store_string(JSON.stringify(out)); f.close(); print("dumped"); quit()
