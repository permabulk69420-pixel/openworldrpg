extends RefCounted
## The dial that shows the hour: noon at the top, midnight at the bottom. tools/dial.py paints it, and here it gets its hand.

const Pen := preload("pen.gd")
# From when on each part of the day is called what.
const NAMES := [[4.8, "Night"], [7., "Dawn"], [11.3, "Morning"], [13.2, "Midday"], [17.8, "Afternoon"], [20., "Evening"], [21.6, "Dusk"], [24., "Night"]]

static func called(hour: float) -> String:
    for n: Array in NAMES:
        if hour < n[0]:
            return n[1]
    return "Night"

static func paint(c: CanvasItem, middle: Vector2, wide: float, hour: float) -> void:
    c.draw_texture_rect(Pen.keep("res://book/dial.webp"), Rect2(middle - Vector2.ONE * wide / 2., Vector2.ONE * wide), false)
    var k := wide / 512.
    var turn := Transform2D((hour - 12.) / 24. * TAU, middle).scaled_local(Vector2.ONE * k)
    var hand := PackedVector2Array([Vector2(-5, 34), Vector2(-4, -88), Vector2(-15, -112), Vector2(0, -184), Vector2(15, -112), Vector2(4, -88), Vector2(5, 34)])
    var edge := turn * hand
    edge.append(edge[0])
    c.draw_polyline(edge, Pen.INK, 9. * k, true)
    c.draw_colored_polygon(turn * hand, Color(.93, .74, .30))
    c.draw_circle(middle, 15. * k, Pen.INK, true, -1., true)
    c.draw_circle(middle, 10.5 * k, Color(.93, .74, .30), true, -1., true)
