extends Resource
## Where somebody can walk in a town: a grid seen from above, made by tools/ways.gd. Finding a way through it is quick.

@export var from: Vector2 # the corner with the lowest x and z
@export var step := .8
@export var size: Vector2i
@export var runs: PackedInt32Array # what is not free: row, first column, how many
var grid: AStarGrid2D

func ready_up() -> void:
    var g := AStarGrid2D.new()
    g.region = Rect2i(Vector2i.ZERO, size)
    g.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
    g.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
    g.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
    g.update()
    for i in range(0, runs.size(), 3):
        g.fill_solid_region(Rect2i(runs[i + 1], runs[i], runs[i + 2], 1))
    grid = g

func has(p: Vector3) -> bool:
    return Rect2i(Vector2i.ZERO, size).has_point(_cell(p))

func _cell(p: Vector3) -> Vector2i:
    return Vector2i(((Vector2(p.x, p.z) - from) / step).floor())

func _middle(c: Vector2i) -> Vector3:
    var p := from + (Vector2(c) + Vector2(.5, .5)) * step
    return Vector3(p.x, 0, p.y)

func clear(p: Vector3) -> bool:
    var c := _cell(p)
    return grid == null or not grid.region.has_point(c) or not grid.is_point_solid(c)

## The free place nearest to this one.
func beside(p: Vector3) -> Vector2i:
    var c := _cell(p).clamp(Vector2i.ZERO, size - Vector2i.ONE)
    if not grid.is_point_solid(c):
        return c
    var best := c
    var least := INF
    for r in range(1, 9):
        for x in range(-r, r + 1):
            for y in range(-r, r + 1):
                var q := c + Vector2i(x, y)
                if maxi(absi(x), absi(y)) == r and grid.region.has_point(q) and not grid.is_point_solid(q) and Vector2(x, y).length() < least:
                    least = Vector2(x, y).length()
                    best = q
        if least < INF:
            return best
    return c

## Corner by corner from one place to the other, or as near to it as one can get. Y is 0.
func way(a: Vector3, b: Vector3) -> PackedVector3Array:
    var out := PackedVector3Array()
    if grid == null:
        return PackedVector3Array([Vector3(b.x, 0, b.z)])
    var cells := grid.get_id_path(beside(a), beside(b), true)
    if cells.is_empty():
        return out
    var last := a
    for i in range(1, cells.size()):
        if not straight(last, _middle(cells[i])):
            last = _middle(cells[i - 1])
            out.append(last)
    out.append(Vector3(b.x, 0, b.z) if clear(b) else _middle(cells[-1]))
    return out

func straight(a: Vector3, b: Vector3) -> bool:
    var n := maxi(1, ceili(Vector2(b.x - a.x, b.z - a.z).length() / (step * .45)))
    for k in range(1, n + 1):
        if not clear(a.lerp(b, k / float(n))):
            return false
    return true
