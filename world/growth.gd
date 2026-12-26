extends Node3D
## Trees, rocks, fences and plants. Each of them goes from one level of detail to the next by itself, when the player is as
## far off as that one likes, and what is not to be seen is not drawn at all. Another thread works out who is what whenever
## the player has gone a little way. The frame then only puts the new lists in, a piece of land at a time.
## tools/pack.gd leaves the lists in the chunks: twenty numbers for each thing, square by square, sixteen squares to a chunk.

const GONE := 9
const CARDS := 8 # the level at which a tree is only a picture
const HOLDS := 1.5 # metres one has to come back before anything changes back
const SPREAD := .24 # how far apart two of a kind may change, as a share of the distance
const MOVED := .8 # metres before it is all looked at again
const BANDS := [9., 16., 24., 33., 44., 56., 70., 90., 115., 150., 200.] # what is nearer is drawn first
const BAND := 312.5 # that many metres make one step in the order, by the engine's reckoning

## Where the first level ends, the second and so on. The last is where it ends for good, or a picture takes over.
const TREE := [36., 82., 112.]
const LIMITS := {
    "sapling_a": [24., 78.], "sapling_b": [16., 48.], "thicket": [22., 50., 84.], "bush_b": [24., 92.], "hedge": [26., 60., 150.],
    "boulder_a": [22., 88.], "boulder_b": [20., 66.], "boulder_c": [28., 125.], "log_a": [20., 66.], "log_b": [20., 66.], "stump": [18., 56.], "snag_a": [30., 130.]}
const LARGE := [28., 78., 165.]
const SMALL := [15., 34., 60.]
const SPECIAL := {"rock_a": [16., 36.], "rock_b": [15., 32.], "stones": [14., 28.], "clover": [14., 32.], "branches": [15., 34.], "roots": [16., 36.], "grass_b": [14., 40.], "turf": [16., 40.], "wheat": [16., 42., 98.], "reeds": [16., 42., 92.], "cabbage": [13., 32., 72.], "flowers_b": [16., 42., 98.]}
## Not all of a kind of plant are drawn to the last: there are so many in a row out there.
const THINS := ["fern_a", "fern_b", "grass_a", "grass_b", "turf", "clover", "meadow", "flowers_a", "flowers_b", "wheat", "nettles", "reeds", "cabbage", "herbs"]
const BIG := ["fir_old", "fir_a", "fir_b", "pine_a", "pine_b"]
const BROAD := ["linden", "oak", "birch", "willow"]
## How many squares a side go together at each level.
const WIDE := [1, 2, 4]
const WIDE_SMALL := [1, 2, 4]

class Kind: # one sort of thing in one chunk
    var kit: String
    var small: bool
    var data: PackedFloat32Array
    var first: PackedInt32Array # where each square begins, and the end of the last
    var at: PackedVector2Array
    var luck: PackedFloat32Array # 0 to 1
    var ends: PackedFloat32Array # for those that thin out: where this one goes
    var level: PackedByteArray
    var whole: PackedInt32Array # the level of a square, -1 if they differ, -2 if nobody has looked yet
    var limits: Array
    var last: int # what it is beyond all of them
    var patches := {} # level * 16 + square -> MultiMeshInstance3D
    var card: PackedFloat32Array # the same for the pictures of trees

class Plot: # a chunk
    var at: Vector2
    var kinds: Array[Kind] = []
    var cards := {} # "trees" or "broad" -> MultiMeshInstance3D
    var tile: Node3D
    var fresh := true # still has its trees drawn by the tile

var plots := {} # node of the chunk -> Plot
var coming: Array[Plot] = []
var meshes := {}
var reach := {} # kit and level -> how far it sticks out, and how high
var paints := {} # of the far trees, as the tiles have them
var task := -1
var ready_: Array = [] # [plot, [[kind or group, key, numbers], ..]], to be put in
var eye := Vector2.INF
var looked := Vector2.INF
var again := false
var warp := false
var turn := 0
var all: Array[GeometryInstance3D] = []
var pictures := {} # kit -> [group, row, height], from far.scn

func _exit_tree() -> void:
    _wait()

func _wait() -> void:
    if task >= 0:
        WorkerThreadPool.wait_for_task_completion(task)
        task = -1

## The same number for the same place here and in leaf.gdshader.
static func luck_at(x: float, z: float) -> float:
    return fposmod(x * .37 + z * .73, 1.)

## The lists of a chunk: {kit: [numbers, how many in each square]}.
func plant(chunk: Node3D, lists: Dictionary, small: bool, tile: Node3D) -> void:
    var plot := Plot.new()
    plot.at = Vector2(chunk.position.x, chunk.position.z)
    plot.tile = tile
    for kit: String in lists:
        var k := Kind.new()
        k.kit = kit
        k.small = small
        k.data = lists[kit][0]
        var counts: PackedInt32Array = lists[kit][1]
        k.first.append(0)
        for n in counts:
            k.first.append(k.first[-1] + n)
        var top := 2
        while top > 0 and not _mesh(kit, top):
            top -= 1
        for level in top:
            _mesh(kit, level)
        var table: Array = SPECIAL.get(kit, SMALL) if small else (TREE if kit in BIG or kit in BROAD or kit == "apple" else LIMITS.get(kit, LARGE))
        k.limits = table.duplicate()
        while k.limits.size() > top + 1:
            k.limits.remove_at(k.limits.size() - 2)
        k.last = CARDS if pictures.has(kit) else GONE
        if kit == "apple":
            k.limits[-1] = LARGE[-1]
        k.level.resize(k.data.size() / 20)
        k.level.fill(GONE)
        k.whole.resize(16)
        k.whole.fill(-2)
        plot.kinds.append(k)
    plots[chunk] = plot
    coming.append(plot)
    again = true

func uproot(chunk: Node3D) -> void:
    if not plots.has(chunk):
        return
    _wait_for_lists()
    var plot: Plot = plots[chunk]
    plots.erase(chunk)
    coming.erase(plot)
    ready_ = ready_.filter(func(r: Array) -> bool: return r[0] != plot)
    var nodes: Array = plot.cards.values()
    for k in plot.kinds:
        nodes.append_array(k.patches.values())
    for node: Node in nodes:
        all.erase(node)
        node.queue_free()
    if is_instance_valid(plot.tile) and not plot.fresh:
        _tile(plot, true)

func _wait_for_lists() -> void:
    if task >= 0:
        WorkerThreadPool.wait_for_task_completion(task)
        task = -1

## Everything at once, for the first picture.
func now(where: Vector3) -> void:
    _wait_for_lists()
    looked = Vector2(where.x, where.z)
    coming.clear()
    _look(plots.values(), looked)
    while ready_:
        _put_in(ready_.pop_back())

func settled() -> bool:
    return task < 0 and ready_.is_empty() and not again

## Called by world.gd in every frame. True if it did something that took time.
func tend(where: Vector3) -> bool:
    turn += 1
    _order(where)
    if task >= 0:
        if not WorkerThreadPool.is_task_completed(task):
            return false
        WorkerThreadPool.wait_for_task_completion(task)
        task = -1
    if ready_:
        var from := Time.get_ticks_usec()
        while ready_ and Time.get_ticks_usec() - from < 700:
            _put_in(ready_.pop_back())
        return true
    eye = Vector2(where.x, where.z)
    if again or eye.distance_to(looked) > MOVED:
        again = false
        looked = eye
        coming.clear()
        task = WorkerThreadPool.add_task(_look.bind(plots.values(), eye), false, "trees and plants")
    return false

## What is near is drawn first, so that it hides what is behind. A few of them in every frame.
func _order(where: Vector3) -> void:
    if all.is_empty():
        return
    for i in mini(12, all.size()):
        var node := all[(turn * 12 + i) % all.size()]
        if not node.visible:
            continue
        var far := where.distance_to(node.global_position + node.custom_aabb.get_center())
        var band := 0
        while band < BANDS.size() and far > BANDS[band]:
            band += 1
        var to := far - BAND * (band + .5)
        if absf(to - node.sorting_offset) > 100.:
            node.sorting_offset = to

# ------------------------------------------------------------------ on the other thread

func _look(those: Array, from: Vector2) -> void:
    var out := []
    for plot: Plot in those:
        # One kind at a time is enough for a frame, only trees and their pictures belong together.
        var parts := {}
        for one: Array in _look_at(plot, from):
            var whose: Variant = one[0] if one[0] is Kind and one[0].last != CARDS else null
            parts.get_or_add(whose, []).append(one)
        for part: Array in parts.values():
            out.append([plot, part])
    # Nearest last, for they are taken from the end.
    out.sort_custom(func(a: Array, b: Array) -> bool: return a[0].at.distance_squared_to(from) > b[0].at.distance_squared_to(from))
    ready_ = out

func _look_at(plot: Plot, from: Vector2) -> Array:
    var out := []
    var cards := {}
    for k in plot.kinds:
        if k.at.is_empty():
            _measure(plot, k)
        var dirty := {}
        for square in 16:
            var a := k.first[square]
            var b := k.first[square + 1]
            if a == b:
                continue
            var low := plot.at + Vector2(square % 4, square / 4) * 16.
            var in_ := from.clamp(low, low + Vector2.ONE * 16.)
            var out_ := Vector2(low.x if from.x > low.x + 8. else low.x + 16., low.y if from.y > low.y + 8. else low.y + 16.)
            var nearest := _pick(k, from.distance_to(in_) - HOLDS, 0.)
            var furthest := _pick(k, from.distance_to(out_) + HOLDS, 1.)
            if nearest == furthest and not (k.ends and nearest < k.limits.size() and from.distance_to(out_) > k.limits[-1] * .28):
                if k.whole[square] == nearest:
                    continue
                for i in range(a, b):
                    dirty[k.level[i]] = dirty.get(k.level[i], 0) | (1 << square)
                    k.level[i] = nearest
                dirty[nearest] = dirty.get(nearest, 0) | (1 << square)
                k.whole[square] = nearest
                continue
            k.whole[square] = -1
            for i in range(a, b):
                var far := from.distance_to(k.at[i])
                var was := k.level[i]
                var now_ := _level(k, i, far)
                if now_ == was:
                    continue
                # Not back again for a step or two.
                if now_ < was and was != GONE and _level(k, i, far + HOLDS) == was:
                    continue
                k.level[i] = now_
                dirty[was] = dirty.get(was, 0) | (1 << square)
                dirty[now_] = dirty.get(now_, 0) | (1 << square)
        for level: int in dirty:
            if level == GONE:
                continue
            if level == CARDS:
                cards[pictures[k.kit][0]] = true
                continue
            var wide: int = (WIDE_SMALL if k.small else WIDE)[level]
            var keys := {}
            for square in 16:
                if dirty[level] >> square & 1:
                    keys[square % 4 / wide * wide + square / 4 / wide * wide * 4] = true
            for corner: int in keys:
                var numbers := PackedFloat32Array()
                for j in wide:
                    for i in wide:
                        _gather(k, level, corner + i + j * 4, k.data, numbers)
                out.append([k, level * 16 + corner, numbers])
    for group: String in cards:
        var numbers := PackedFloat32Array()
        for k in plot.kinds:
            if k.last == CARDS and pictures[k.kit][0] == group:
                for square in 16:
                    _gather(k, CARDS, square, k.card, numbers)
        out.append([group, 0, numbers])
    return out

static func _gather(k: Kind, level: int, square: int, from: PackedFloat32Array, into: PackedFloat32Array) -> void:
    var a := k.first[square]
    var b := k.first[square + 1]
    if a == b:
        return
    if k.whole[square] == level:
        into.append_array(from.slice(a * 20, b * 20))
        return
    if k.whole[square] != -1:
        return
    var start := -1
    for i in range(a, b + 1):
        var is_ := i < b and k.level[i] == level
        if is_ and start < 0:
            start = i
        elif not is_ and start >= 0:
            into.append_array(from.slice(start * 20, i * 20))
            start = -1

static func _pick(k: Kind, far: float, luck: float) -> int:
    for level in k.limits.size():
        if far < k.limits[level] * (1. + SPREAD * (.5 - luck)):
            return level
    return k.last

static func _level(k: Kind, i: int, far: float) -> int:
    if k.ends and far > k.ends[i]:
        return GONE
    return _pick(k, far, k.luck[i])

func _measure(plot: Plot, k: Kind) -> void:
    var n := k.data.size() / 20
    var thins := k.small and k.kit in THINS
    k.at.resize(n)
    k.luck.resize(n)
    if thins:
        k.ends.resize(n)
    if k.last == CARDS:
        k.card = k.data.duplicate()
    for i in n:
        var p := plot.at + Vector2(k.data[i * 20 + 3], k.data[i * 20 + 11])
        k.at[i] = p
        # At the last limit nothing may be drawn that the shader still wants to see, so there luck is as it is there.
        k.luck[i] = luck_at(p.x, p.y)
        if thins:
            k.ends[i] = _ends(k.luck[i]) * k.limits[-1]
        if k.card:
            k.card[i * 20 + 12] = pictures[k.kit][1]
            k.card[i * 20 + 13] = pictures[k.kit][2]

## The share of the last limit to which this one is drawn. leaf.gdshader sinks it into the ground just before.
static func _ends(luck: float) -> float:
    return 1. if luck < .3 else lerpf(.88, .30, (luck - .3) / .7)

# ------------------------------------------------------------------ and what comes of it

func _put_in(work: Array) -> void:
    var plot: Plot = work[0]
    for one: Array in work[1]:
        if one[0] is Kind:
            _patch(plot, one[0], one[1], one[2])
        else:
            _pictures(plot, one[0], one[2])
    if plot.fresh and work[1].any(func(one: Array) -> bool: return one[0] is String or one[0].last == CARDS):
        plot.fresh = false
        _tile(plot, false)

## The pictures of the trees in this chunk, drawn by the tile while nobody else does.
func _tile(plot: Plot, on: bool) -> void:
    if not plot.tile or plot.kinds.is_empty() or plot.kinds[0].small:
        return
    for group in ["Trees", "Broad"]:
        var node := plot.tile.get_node_or_null(group)
        if node:
            node.visible = on

func _mesh(kit: String, level: int) -> Mesh:
    var key := kit + str(level)
    if not meshes.has(key):
        var path := "res://world/kits/%s_LOD%d.res" % [kit, level]
        meshes[key] = load(path) if ResourceLoader.exists(path) else null
        if meshes[key]:
            var box: AABB = meshes[key].get_aabb()
            reach[key] = [maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z)), box.position.y, box.end.y]
    return meshes[key]

func _patch(plot: Plot, k: Kind, key: int, numbers: PackedFloat32Array) -> void:
    var node: MultiMeshInstance3D = k.patches.get(key)
    if numbers.is_empty():
        if node:
            node.visible = false
        return
    if not node:
        var level := key / 16
        var wide: int = (WIDE_SMALL if k.small else WIDE)[level]
        var corner := key % 16
        var most := 0
        var box := AABB()
        var size: Array = reach[k.kit + str(level)]
        for j in wide:
            for i in wide:
                var square := corner + i + j * 4
                most += k.first[square + 1] - k.first[square]
                box = _around(box, k.data, k.first[square], k.first[square + 1], size)
        node = _new(plot, "%s_%d" % [k.kit, level], _mesh(k.kit, level), most, box)
        k.patches[key] = node
    _fill(node, numbers)

func _pictures(plot: Plot, group: String, numbers: PackedFloat32Array) -> void:
    var node: MultiMeshInstance3D = plot.cards.get(group)
    if numbers.is_empty():
        if node:
            node.visible = false
        return
    if not node:
        var most := 0
        var box := AABB()
        for k in plot.kinds:
            if k.last == CARDS and pictures[k.kit][0] == group:
                most += k.level.size()
                box = _around(box, k.data, 0, k.level.size(), [7., 0., 28.])
        node = _new(plot, group, preload("res://world/kits/card.res"), most, box)
        node.material_override = paints[group]
        plot.cards[group] = node
    _fill(node, numbers)

static func _around(box: AABB, data: PackedFloat32Array, from: int, to: int, size: Array) -> AABB:
    for i in range(from, to):
        var at := i * 20
        var p := Vector3(data[at + 3], data[at + 7], data[at + 11])
        var up := Vector3(data[at + 1], data[at + 5], data[at + 9]).length()
        var out: float = size[0] * maxf(Vector3(data[at], data[at + 4], data[at + 8]).length(), Vector3(data[at + 2], data[at + 6], data[at + 10]).length()) + .3
        var one := AABB(p + Vector3(-out, size[1] * up - .3, -out), Vector3(out * 2., (size[2] - size[1]) * up + .6, out * 2.))
        box = one if box.size == Vector3.ZERO else box.merge(one)
    return box

func _new(plot: Plot, label: String, mesh: Mesh, most: int, box: AABB) -> MultiMeshInstance3D:
    var node := MultiMeshInstance3D.new()
    var many := MultiMesh.new()
    many.transform_format = MultiMesh.TRANSFORM_3D
    many.use_colors = true
    many.use_custom_data = true
    many.mesh = mesh
    many.instance_count = most
    node.multimesh = many
    node.custom_aabb = box
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    node.position = Vector3(plot.at.x, 0, plot.at.y)
    node.name = label
    add_child(node, true)
    all.append(node)
    return node

func _fill(node: MultiMeshInstance3D, numbers: PackedFloat32Array) -> void:
    var many := node.multimesh
    var n := numbers.size() / 20
    numbers.resize(many.instance_count * 20)
    many.visible_instance_count = n
    many.buffer = numbers
    both(many)
    node.visible = true

## With SpaceWarp the engine keeps two copies of a list, the one it draws and the one of the frame before, and takes the
## difference for movement. When anything changes they trade places, even if one of them has never been filled: then rubbish
## is drawn, or taken for movement, and there are black patches for a moment. A list that is written to is copied out whole.
## So one number is written, the engine is made to look at it, and the same once more: that fills both.
static func both(many: MultiMesh) -> void:
    if many.visible_instance_count == 0:
        return
    var same := many.get_instance_custom_data(0)
    many.set_instance_custom_data(0, same)
    RenderingServer.multimesh_get_aabb(many.get_rid())
    many.set_instance_custom_data(0, same)
