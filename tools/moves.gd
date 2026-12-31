extends SceneTree
## Lends the townspeople what only the men of the camp can do: running, falling and standing on guard. Each move is turned over
## onto the body of the one who gets it, for bodies are not all alike. Writes people/moves/<kind>.res. From the repo root:
##     godot --headless --xr-mode off --script tools/moves.gd [-- kind ...]

const FROM := "bandit_a"
const WOMEN := ["maid", "goodwife", "matron", "breadwife"]
const GUARDS := ["guard_a", "guard_b", "watch_a", "watch_b", "watch_c", "watch_d"]
const ALL := ["smith", "farmer", "butcher", "maid", "breadwife", "clothier", "grower", "loader", "goodwife", "matron", "tenant", "elder", "carter"]
const STANDS := {"carter": "loader"} # who only ever sat, and from whom he learns to stand and to walk
const ARM := ["clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"]
const MIRROR := Basis(Vector3(-1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1))

class Body:
    var kind: String
    var bones: Skeleton3D
    var player: AnimationPlayer
    var path: String

    func _init(k: String) -> void:
        kind = k
        var n: Node = load("res://people/%s.glb" % k).instantiate()
        bones = n.find_children("*", "Skeleton3D", true, false)[0]
        player = n.find_children("*", "AnimationPlayer", true, false)[0]
        path = String(player.get_animation("idle" if player.has_animation("idle") else player.get_animation_list()[0]).track_get_path(0)).get_slice(":", 0)

    ## How every bone has turned from the way it was made, and where the pelvis is, at a moment of a clip.
    func at(clip: String, t: float) -> Dictionary:
        var a := player.get_animation(clip)
        var local := {}
        for i in bones.get_bone_count():
            local[i] = bones.get_bone_rest(i)
        for k in a.get_track_count():
            var i := bones.find_bone(String(a.track_get_path(k)).get_slice(":", 1))
            if i < 0:
                continue
            if a.track_get_type(k) == Animation.TYPE_ROTATION_3D:
                local[i] = Transform3D(Basis(a.rotation_track_interpolate(k, t)), local[i].origin)
            elif a.track_get_type(k) == Animation.TYPE_POSITION_3D:
                local[i] = Transform3D(local[i].basis, a.position_track_interpolate(k, t))
        var whole := {}
        var turns := {}
        for i in bones.get_bone_count():
            var up := bones.get_bone_parent(i)
            whole[i] = local[i] if up < 0 else whole[up] * local[i]
            turns[bones.get_bone_name(i)] = (whole[i].basis * bones.get_bone_global_rest(i).basis.inverse()).orthonormalized()
        var p := bones.find_bone("pelvis")
        return {"turns": turns, "moved": whole[p].origin - bones.get_bone_global_rest(p).origin}

func _initialize() -> void:
    var want := Array(OS.get_cmdline_user_args())
    var from := Body.new(FROM)
    for kind: String in ALL + GUARDS:
        if want and not kind in want:
            continue
        var to := Body.new(kind)
        var lib := AnimationLibrary.new()
        var tall := _hip(to) / _hip(from)
        for clip: String in ["fall_back", "fall_front"]:
            lib.add_animation(clip, _turned(from, to, clip, tall, 24., func(t: float) -> Dictionary: return from.at(clip, t)))
        if kind in GUARDS:
            lib.add_animation("guard", _turned(from, to, "guard", tall, 12., func(t: float) -> Dictionary: return from.at("guard", t)))
            lib.add_animation("run", _turned(from, to, "run", tall, 24., func(t: float) -> Dictionary: return from.at("run", t)))
            # With the spear upright beside him, as he walks with it.
            var carried := to.at("walk", 0.)
            lib.add_animation("run_spear", _turned(from, to, "run", tall, 24., func(t: float) -> Dictionary: return _with_arm(from.at("run", t), carried)))
        else:
            var half := from.player.get_animation("run").length / 6.
            lib.add_animation("run", _turned(from, to, "run", tall, 24., func(t: float) -> Dictionary: return _both(from, t, half, .78 if kind in WOMEN else 1.)))
            if STANDS.has(kind):
                var other := Body.new(STANDS[kind])
                for clip: String in ["idle", "walk"]:
                    lib.add_animation(clip, _turned(other, to, clip, _hip(to) / _hip(other), 16., func(t: float) -> Dictionary: return other.at(clip, t)))
            elif not to.player.has_animation("walk"):
                lib.add_animation("walk", _turned(from, to, "walk", tall, 16., func(t: float) -> Dictionary: return from.at("walk", t)))
        ResourceSaver.save(lib, "res://people/moves/%s.res" % kind, ResourceSaver.FLAG_COMPRESS)
        print("MOVES ", kind, " ", lib.get_animation_list(), " ", FileAccess.open("res://people/moves/%s.res" % kind, FileAccess.READ).get_length() / 1024, " KB")
    quit()

static func _hip(b: Body) -> float:
    return b.bones.get_bone_global_rest(b.bones.find_bone("pelvis")).origin.y

static func _of_arm(bone: String, side: String) -> bool:
    return bone.ends_with(side) and ARM.any(func(a: String) -> bool: return bone.begins_with(a))

## He runs with a sword up in his right hand. Who has none swings that arm like the other, half a stride later.
func _both(b: Body, t: float, half: float, much: float) -> Dictionary:
    var now := b.at("run", t)
    var long := b.player.get_animation("run").length
    var other := b.at("run", fposmod(t + half, long))
    var chest: Basis = now.turns.spine_03
    var its: Basis = (other.turns.spine_03 as Basis).inverse()
    for bone: String in now.turns:
        if _of_arm(bone, "_r"):
            var left: Basis = its * (other.turns[bone.trim_suffix("_r") + "_l"] as Basis)
            now.turns[bone] = chest * (MIRROR * left * MIRROR)
        elif much < 1. and (bone.begins_with("thigh") or bone.begins_with("calf") or bone.begins_with("foot") or bone.begins_with("ball")):
            now.turns[bone] = Basis((now.turns[bone] as Basis).get_rotation_quaternion().slerp(Quaternion.IDENTITY, 1. - much))
    return now

func _with_arm(now: Dictionary, carried: Dictionary) -> Dictionary:
    var chest: Basis = now.turns.spine_03
    var its: Basis = (carried.turns.spine_03 as Basis).inverse()
    for bone: String in now.turns:
        if _of_arm(bone, "_r"):
            now.turns[bone] = chest * its * (carried.turns[bone] as Basis)
    return now

func _turned(from: Body, to: Body, clip: String, tall: float, fps: float, pose: Callable) -> Animation:
    var was := from.player.get_animation(clip)
    var a := Animation.new()
    a.length = was.length
    a.loop_mode = Animation.LOOP_LINEAR if clip in ["run", "walk", "guard", "idle"] else Animation.LOOP_NONE
    var n := maxi(2, ceili(was.length * fps) + 1)
    var keys := {}
    var hips := []
    for k in n:
        var now: Dictionary = pose.call(was.length * k / (n - 1.))
        var whole := {}
        for i in to.bones.get_bone_count():
            var name_ := to.bones.get_bone_name(i)
            var up := to.bones.get_bone_parent(i)
            var rest := to.bones.get_bone_global_rest(i)
            whole[i] = (now.turns.get(name_, Basis.IDENTITY) as Basis) * rest.basis
            var local: Basis = whole[i] if up < 0 else (whole[up] as Basis).inverse() * whole[i]
            keys.get_or_add(i, []).append(local.orthonormalized().get_rotation_quaternion())
            if name_ == "pelvis":
                var at: Vector3 = rest.origin + (now.moved as Vector3) * tall
                hips.append(at if up < 0 else to.bones.get_bone_global_rest(up).affine_inverse() * at)
    for i: int in keys:
        var track := a.add_track(Animation.TYPE_ROTATION_3D)
        a.track_set_path(track, "%s:%s" % [to.path, to.bones.get_bone_name(i)])
        var all: Array = keys[i]
        var still := all.all(func(q: Quaternion) -> bool: return absf(q.dot(all[0])) > .99999)
        for k in (1 if still else n):
            a.rotation_track_insert_key(track, was.length * k / (n - 1.), all[k])
    var track := a.add_track(Animation.TYPE_POSITION_3D)
    a.track_set_path(track, "%s:pelvis" % to.path)
    for k in n:
        a.position_track_insert_key(track, was.length * k / (n - 1.), hips[k])
    return a
