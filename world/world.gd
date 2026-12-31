extends Node3D
## Keeps the world loaded round the player. Every chunk has three versions: `near` with all its
## detail and collision, `mid` with plain land and simple houses, and a tile of `far`, which is
## always there. What grows and stands about on them is growth.gd's. Files load and are unpacked on other threads, one at a time, and join the world a few pieces a frame, so
## that no frame has to wait for them. They leave it in the same way.

const NEAR := [146., 168.] # load within the first distance, drop beyond the second
const MID := [222., 246.]
# Where one version of a chunk hands over to the next. tools/pack.gd sets the rest.
const LAND_MID := 124.
const LAND_FAR := 205.
const TOWN_MID := 58.
const TOWN_FAR := 172.
const HOLDS := 2. # metres beyond that before anything changes back
const OUTDOORS := 2 # the layer of land and houses, so that nobody sees them from a room
const SPARE := 1100 # microseconds of a frame that may go to putting pieces in or taking them out

@export var player: Node3D

class Chunk:
    var at: Vector2i
    var near: Node3D
    var mid: Node3D
    var tile: Node3D
    var block: Node3D # that and three others in one, for when none of the four has more
    var parts: Array[Part] = []

## Something of a chunk that there are several versions of, of which exactly one is ever shown. The engine has visibility
## parents for this, but it loses count of them after many pieces have come and gone, and then there is a hole in the land.
class Part:
    var tile: Node3D # as it is far off, if there is such a one,
    var ends := INF # and how near it stays that
    var at: Vector3
    var close := false
    var pairs: Array[Pair] = []

class Pair:
    var mid: Node3D
    var near: Node3D
    var ends := INF # how far out the near one goes
    var at: Vector3
    var fine := true

var chunks: Dictionary[Vector2i, Chunk] = {}
var far: Node3D
var size := 64.
var waiting := {} # path -> [chunk, is it near]
var unpacking := -1 # the task that does it
var root: Node3D # what came out,
var pieces: Array[Node] = [] # what is still to be hung on it, last first
var whose: Chunk # and what it is
var fine := false
var growth: Node3D
var thins: Array[MultiMeshInstance3D] = [] # the far trees, of which fewer are drawn the further off they are
var going: Array[Node3D] = [] # those on their way out
var busy: Array[Chunk] = [] # those with more than their tile
var turn := 0 # counts the frames, for what need not be done in every one
var here := Vector3(1., 1., 0.)
var stream: PackedVector3Array
var shore: PackedVector3Array # of the lake
var lake := PackedVector2Array()
var basin := Rect2()
var brooks := {} # points of the stream by squares of eight metres
var sun_way := Vector3.UP # day.gd sets this and the next two
var suns := Vector3(0, 0, 1) # how much each of the baked suns counts now
var lows := Vector2.ZERO
var glare := 1. # how strong its shadows are, 0 to 1
var night := 0.
var hour := 12.
var forge: Node3D # its fire
var indoors: Node3D # the room the player is in, if he is in one
var put_by: Array[Node3D] = [] # what is hidden until he comes out
@onready var brook: AudioStreamPlayer3D = $Brook
@onready var lap: AudioStreamPlayer3D = $Lap
@onready var voices: Node3D = $Voices

func _ready() -> void:
    preload("res://combat/loose.gd").world = self
    far = load("res://world/far/far.scn").instantiate()
    _wake(far)
    _outdoors(far)
    add_child(far)
    size = far.get_meta("chunk")
    growth = preload("growth.gd").new()
    growth.name = "Growth"
    growth.pictures = far.get_meta("pictures")
    for group: String in ["trees", "broad"]:
        # Where there is still a model of the tree, its picture comes up slowly.
        growth.paints[group] = load("res://world/materials/far_%s.res" % group).duplicate()
        growth.paints[group].set_shader_parameter("comes", Vector2(growth.TREE[2], growth.TREE[3]))
    add_child(growth)
    for node: Node in far.find_children("*", "MultiMeshInstance3D", true, false):
        if node.has_meta("until"):
            thins.append(node)
    stream = far.get_meta("stream")
    shore = far.get_meta("shore")
    voices.start(far.get_meta("voices"))
    if far.has_meta("forge"):
        forge = preload("fire.gd").new()
        forge.transform = far.get_meta("forge")
        add_child(forge)
    var region: Rect2i = far.get_meta("region")
    for z in range(region.position.y, region.end.y):
        for x in range(region.position.x, region.end.x):
            var c := Chunk.new()
            c.at = Vector2i(x, z)
            c.tile = far.get_node("tile_%d_%d" % [x, z])
            c.block = far.get_node("block_%d_%d" % [x - posmod(x - region.position.x, 2), z - posmod(z - region.position.y, 2)])
            chunks[c.at] = c
    _edge(Rect2(Vector2(region.position) * size, Vector2(region.size) * size).grow(-12.))
    player.global_position = far.get_meta("start") + Vector3.UP * .05
    player.rotation.y = PI
    # Everything round the start has to be there before the first frame.
    for c in _by_distance():
        if _away(c) < NEAR[0]:
            _join(c, true, load(_path(c, true)))
        if _away(c) < MID[0]:
            _join(c, false, load(_path(c, false)))
    for c: Chunk in chunks.values():
        _link(c)
    growth.now(player.global_position)
    for node in thins:
        _thin(node)

func loaded() -> int:
    return chunks.values().filter(func(c: Chunk): return c.near != null).size()

func _path(c: Chunk, near: bool) -> String:
    return "res://world/%s/%d_%d.scn" % ["near" if near else "mid", c.at.x, c.at.y]

func _away(c: Chunk) -> float:
    var p := player.global_position
    return Vector2(p.x - (c.at.x + .5) * size, p.z - (c.at.y + .5) * size).length()

func _by_distance() -> Array:
    var all := chunks.values()
    all.sort_custom(func(a: Chunk, b: Chunk): return _away(a) < _away(b))
    return all

func _process(delta: float) -> void:
    _shade(delta)
    turn += 1
    if turn % 8 == 0:
        _flow(1. - pow(.9, 8.))
    _thin(thins[turn % thins.size()])
    for i in mini(12, busy.size()):
        _pick(busy[(turn * 12 + i) % busy.size()])
    # One of these things a frame at most.
    if growth.tend(player.global_position):
        return
    if unpacking >= 0:
        if WorkerThreadPool.is_task_completed(unpacking):
            WorkerThreadPool.wait_for_task_completion(unpacking)
            unpacking = -1
            root.visible = false
            add_child(root)
        return
    if root:
        _hang()
        return
    if going:
        _clear()
        return
    for path: String in waiting:
        var state := ResourceLoader.load_threaded_get_status(path)
        if state == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
            continue
        var c: Chunk = waiting[path][0]
        var near: bool = waiting[path][1]
        waiting.erase(path)
        if state == ResourceLoader.THREAD_LOAD_LOADED:
            var scene: PackedScene = ResourceLoader.load_threaded_get(path)
            if _away(c) < (NEAR if near else MID)[1]:
                whose = c
                fine = near
                unpacking = WorkerThreadPool.add_task(_unpack.bind(scene))
        return
    # Nobody gets far enough in these few frames to need more land.
    if turn % 6:
        return
    for c: Chunk in chunks.values():
        var away := _away(c)
        if c.near and away > NEAR[1]:
            _leave(c.near)
            c.near = null
            _link(c)
            return
        if c.mid and away > MID[1]:
            _leave(c.mid)
            c.mid = null
            _link(c)
            return
    if waiting.is_empty():
        var best: Chunk
        var near := false
        var least := INF
        for c: Chunk in chunks.values():
            var away := _away(c)
            if not c.near and away < NEAR[0] and away < least and not waiting.has(_path(c, true)):
                best = c
                near = true
                least = away
            elif not c.mid and away < MID[0] and away < least and not waiting.has(_path(c, false)):
                best = c
                near = false
                least = away
        if best:
            var path := _path(best, near)
            waiting[path] = [best, near]
            ResourceLoader.load_threaded_request(path)

## On another thread: make the nodes and take them apart again. In the order they were packed, for some look for others.
func _unpack(scene: PackedScene) -> void:
    var made: Node3D = scene.instantiate()
    _outdoors(made)
    var all := made.get_children()
    for node in all:
        node.owner = null
        made.remove_child(node)
    all.reverse()
    pieces.assign(all)
    root = made

func _hang() -> void:
    var from := Time.get_ticks_usec()
    while pieces and Time.get_ticks_usec() - from < SPARE:
        var node: Node = pieces.pop_back()
        _wake_one(node)
        root.add_child(node)
        if node is PhysicsBody3D or node is MeshInstance3D:
            return # big enough to have a frame to itself
    if pieces:
        return
    root.visible = true
    if fine:
        whose.near = root
    else:
        whose.mid = root
    growth.plant(root, root.get_meta("grows"), fine, whose.tile)
    root.remove_meta("grows")
    _link(whose)
    root = null
    whose = null

## How many of the far trees there are to draw: tools/pack.gd has put them in the order in which far_tree.gdshader drops them.
func _thin(node: MultiMeshInstance3D) -> void:
    if not node.is_visible_in_tree():
        return
    var box := node.custom_aabb
    box.position += node.global_position
    var p := player.global_position
    var off := Vector2(maxf(maxf(box.position.x - p.x, p.x - box.end.x), 0.), maxf(maxf(box.position.z - p.z, p.z - box.end.z), 0.)).length()
    var goes: PackedFloat32Array = node.get_meta("until")
    var n := goes.bsearch(-smoothstep(240., 620., off))
    if node.multimesh.visible_instance_count != n:
        node.multimesh.visible_instance_count = n
        growth.both(node.multimesh)

func _leave(node: Node3D) -> void:
    growth.uproot(node)
    node.visible = false
    going.append(node)

func _clear() -> void:
    var from := Time.get_ticks_usec()
    var node: Node3D = going.back()
    while node.get_child_count() and Time.get_ticks_usec() - from < SPARE:
        node.get_child(-1).free()
    if not node.get_child_count():
        node.queue_free()
        going.pop_back()

## Is everything here that ought to be, and nothing on its way?
func settled() -> bool:
    if waiting or root or unpacking >= 0 or not growth.settled():
        return false
    return chunks.values().all(func(c: Chunk) -> bool: return (c.near or _away(c) >= NEAR[0]) and (c.mid or _away(c) >= MID[0]))

func _join(c: Chunk, near: bool, scene: PackedScene) -> void:
    var node: Node3D = scene.instantiate()
    _wake(node)
    _outdoors(node)
    add_child(node)
    if near:
        c.near = node
    else:
        c.mid = node
    growth.plant(node, node.get_meta("grows"), near, c.tile)
    node.remove_meta("grows")
    _link(c)

## While SpaceWarp is on, Godot 4.7 keeps two copies of every MultiMesh and draws a newly loaded one from the copy it has
## not filled. Writing any one instance makes it fill both. Without this the trees and grass of new chunks do not show.
func _wake(scene: Node) -> void:
    for node: MultiMeshInstance3D in scene.find_children("*", "MultiMeshInstance3D", true, false):
        _wake_one(node)

func _wake_one(node: Node) -> void:
    var many: MultiMesh = node.multimesh if node is MultiMeshInstance3D else null
    if many and many.instance_count > 0 and many.use_custom_data:
        many.set_instance_custom_data(0, many.get_instance_custom_data(0))

## The player goes into a room. The land and the houses stay where they are, and only his eyes no longer see them.
func stay_behind(eyes: Camera3D) -> void:
    eyes.cull_mask &= ~OUTDOORS
    var kept: Array = [far, root] + going
    for c: Chunk in chunks.values():
        kept.append_array([c.near, c.mid])
    for node: Node in get_children():
        if node is Node3D and node.visible and not kept.has(node):
            node.visible = false
            put_by.append(node)

func come_back(eyes: Camera3D) -> void:
    eyes.cull_mask |= OUTDOORS
    for node in put_by:
        if is_instance_valid(node):
            node.visible = true
    put_by.clear()

func _outdoors(node: Node) -> void:
    if node is GeometryInstance3D:
        node.layers = OUTDOORS
    for g: GeometryInstance3D in node.find_children("*", "GeometryInstance3D", true, false):
        g.layers = OUTDOORS

## Four tiles are drawn as one where that will do.
func _share(c: Chunk) -> void:
    var four := chunks.values().filter(func(o: Chunk) -> bool: return o.block == c.block)
    var whole := four.all(func(o: Chunk) -> bool: return o.mid == null and o.near == null)
    if whole == c.block.visible and c.block.has_meta("told"):
        return
    c.block.set_meta("told", true)
    c.block.visible = whole
    for o: Chunk in four:
        for node: Node3D in o.tile.get_children():
            if node is MultiMeshInstance3D:
                node.visible = not whole and not (o.mid and growth.plots.has(o.mid) and not growth.plots[o.mid].fresh)
        _pick(o)

## Find out which versions there are of everything in a chunk, whenever one of them has come or gone.
func _link(c: Chunk) -> void:
    c.parts.clear()
    var land := Part.new()
    var town := Part.new()
    var rest := Part.new() # there is nothing of it on the tile
    land.tile = c.tile.get_node_or_null("Land")
    town.tile = c.tile.get_node_or_null("Town")
    land.ends = LAND_FAR
    town.ends = TOWN_FAR
    var those := {}
    for from: Node3D in [c.mid, c.near]:
        if not from:
            continue
        for node: Node in from.get_children():
            if node is not GeometryInstance3D or from == c.near and not (node.name == &"Land" or node.name.begins_with("Town") or those.has(node.name)):
                continue
            var pair: Pair = those.get(node.name)
            if not pair:
                pair = Pair.new()
                pair.at = _middle(node)
                those[node.name] = pair
                (land if node.name == &"Land" else (town if node.name.begins_with("Town") else rest)).pairs.append(pair)
            if from == c.mid:
                pair.mid = node
                pair.ends = LAND_MID if node.name == &"Land" else TOWN_MID
            else:
                pair.near = node
    for part: Part in [land, town, rest]:
        if part.tile or part.pairs:
            part.at = _middle(part.tile) if part.tile else Vector3.ZERO
            if not c.mid:
                part.ends = INF
            c.parts.append(part)
    busy.erase(c)
    if c.mid or c.near:
        busy.append(c)
    _share(c)
    _pick(c)

func _middle(node: GeometryInstance3D) -> Vector3:
    return (node.global_transform * node.get_aabb()).get_center()

## Show the one version of everything in a chunk that is right for where the player is.
func _pick(c: Chunk) -> void:
    var eye := player.global_position + Vector3.UP * 1.6
    for part in c.parts:
        part.close = not part.pairs.is_empty() and (part.tile == null or eye.distance_to(part.at) < part.ends + (HOLDS if part.close else 0.))
        if part.tile:
            part.tile.visible = not part.close and not (c.block.visible and part.tile.name == &"Land")
        for pair in part.pairs:
            pair.fine = pair.near != null and (pair.mid == null or eye.distance_to(pair.at) < pair.ends + (HOLDS if pair.fine else 0.))
            if pair.mid:
                pair.mid.visible = part.close and not pair.fine
            if pair.near:
                pair.near.visible = part.close and pair.fine

## What sun, sky and lamplight reaches the player, for the hands.
func _shade(delta: float) -> void:
    here = here.lerp(light_at(player.global_position, here), 1. - exp(-delta * 5.))
    RenderingServer.global_shader_parameter_set(&"shade_here", here)

## How much sun, sky and lamplight reaches the ground at a place, or `otherwise` if it is not loaded.
func light_at(p: Vector3, otherwise := Vector3(1., 1., 0.)) -> Vector3:
    if indoors:
        return indoors.light_at(p, otherwise)
    var c: Chunk = chunks.get(Vector2i(floori(p.x / size), floori(p.z / size)))
    if not c or not c.near:
        return otherwise
    var map: PackedByteArray = c.near.get_meta("light")
    var i := clampi(int((p.x / size - c.at.x) * 64.), 0, 63)
    var j := clampi(int((p.z / size - c.at.y) * 64.), 0, 63)
    var k := (j * 64 + i) * 8
    var sun := map[k] * suns.x + map[k + 1] * suns.y + map[k + 2] * suns.z + map[k + 4] * lows.x + map[k + 5] * lows.y
    return Vector3(sun, map[k + 3], map[k + 7]) / 255.

## The height of the land at a place, or NAN if it is not loaded.
func height_at(x: float, z: float) -> float:
    if indoors:
        return indoors.height_at(x, z)
    var c: Chunk = chunks.get(Vector2i(floori(x / size), floori(z / size)))
    if not c or not c.near:
        return NAN
    var land: CollisionShape3D = c.near.get_node("Body/Land")
    var map: HeightMapShape3D = land.shape
    var step := land.scale.x
    var u := (x - c.at.x * size) / step
    var v := (z - c.at.y * size) / step
    var i := mini(int(u), map.map_width - 2)
    var j := mini(int(v), map.map_depth - 2)
    var h := map.map_data
    var k := j * map.map_width + i
    return lerpf(lerpf(h[k], h[k + 1], u - i), lerpf(h[k + map.map_width], h[k + map.map_width + 1], u - i), v - j) * step

## The two bridges, by their middle and how they are turned. tools/works.py says how they are humped.
const BRIDGES := [[Vector3(30.6, -12.22, 409.), 0.], [Vector3(0, -30.72, 1138.), -.6]]

## How high the roadway of a bridge is there, or NAN where there is none.
func deck_at(x: float, z: float) -> float:
    for b: Array in BRIDGES:
        var p := Basis(Vector3.UP, b[1]).inverse() * (Vector3(x, 0, z) - (b[0] as Vector3) * Vector3(1, 0, 1))
        if absf(p.x) < 7.2 and absf(p.z) < 1.62:
            return b[0].y + .7 * pow(cos(PI * minf(absf(p.x) / 14., .5)), 2.)
    return NAN

## What somebody stands on: the ground, or a bridge over it.
func floor_at(x: float, z: float) -> float:
    var y := height_at(x, z)
    var deck := deck_at(x, z)
    return y if is_nan(deck) or is_nan(y) else maxf(y, deck)

## Is there water there, too deep to walk in dry?
func wet(x: float, z: float) -> bool:
    var p := Vector2(x, z)
    if lake.is_empty():
        for at in shore:
            lake.append(Vector2(at.x, at.z))
            basin = basin.expand(lake[-1]) if lake.size() > 1 else Rect2(lake[-1], Vector2.ZERO)
        for at in stream:
            var c := Vector2i(floori(at.x / 8.), floori(at.z / 8.))
            brooks.get_or_add(c, []).append(Vector2(at.x, at.z))
    if basin.has_point(p) and Geometry2D.is_point_in_polygon(p, lake):
        return true
    var c := Vector2i(floori(x / 8.), floori(z / 8.))
    for i in range(-1, 2):
        for j in range(-1, 2):
            for q: Vector2 in brooks.get(c + Vector2i(i, j), []):
                if q.distance_squared_to(p) < 9.:
                    return true
    return false

## The brook and the lake are heard from their nearest points.
func _flow(step: float) -> void:
    brook.global_position = brook.global_position.lerp(_nearest(stream), step)
    lap.global_position = lap.global_position.lerp(_nearest(shore), step)

func _nearest(line: PackedVector3Array) -> Vector3:
    var best := line[0]
    var p := player.global_position
    var least := INF
    for at in line:
        var far := at.distance_squared_to(p)
        if far < least:
            least = far
            best = at
    return best

## Nothing is built beyond this yet.
func _edge(land: Rect2) -> void:
    var body := StaticBody3D.new()
    add_child(body)
    for way: Vector3 in [Vector3.LEFT, Vector3.RIGHT, Vector3.FORWARD, Vector3.BACK]:
        var wall := CollisionShape3D.new()
        var plane := WorldBoundaryShape3D.new()
        plane.plane = Plane(-way, -maxf(way.dot(Vector3(land.position.x, 0, land.position.y)), way.dot(Vector3(land.end.x, 0, land.end.y))))
        wall.shape = plane
        body.add_child(wall)
