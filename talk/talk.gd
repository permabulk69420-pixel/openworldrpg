extends Node3D
## Talking to people. Walk up to somebody who has something to say, look at them, and a slip of vellum comes up beside them
## with their words and what you can say back. Point at a line and pull the trigger, or touch it. Walk off and it is gone.
## Those who sell things have the book opened at their wares.

const Folk := preload("folk.gd")
const Pen := preload("res://book/pen.gd")
const NEAR := 2.0 # how close one has to stand, from head to head on the level
const LEAVE := 2.7
const DOTS := Vector2i(1000, 640) # it grows with what is on it
const WIDE := .46 # metres
const OUT := .74 # how far from the eyes the slip hangs
const LINE := 74.

@export var world: Node3D
@export var people: Node3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var doors: Node3D
@export var book: Node3D
@export var day: Node3D
@export var brew: Node3D
@export var life: Node3D
@export var combat: Node3D
@export var law: Node3D

var passing := 0.
var passed := {} # who has said something in passing, and when
var who: Node3D # somebody of the town, or a guest in a room
var folk: Dictionary
var path := [] # the lists of things to say that were gone into
var tall := 640.
var met := {}
enum { OPEN, HEARD, ASKED, BROUGHT, MADE, DONE }
var stages := {} # how far it is with what each of them asked for
var practised := false # he has been in the ring with the swordmaster since Bohdan told him to
var drawn := false # and has had Bohdan's sword in his hand
var owned := false # he had a bow before Tomas lent him one
var proofs := {} # what has been done for somebody who does not want a thing brought
var mouth := AudioStreamPlayer3D.new()
var ends := false # it has been said, and they part
var after := Callable() # and what comes of it
var says := "" # what they have just said
var much := 0. # how far the slip has come up
var up := false
var had := false # there has been a goodbye: not again until you have been away
var looking := 0.
var stocks := {} # what each still has, and on which day that was
var over := [-1, -1]
var pressed: Array[bool] = [true, true]
var touching: Array[bool] = [true, true]
var asleep := false
var speaks := 0.

var page := SubViewport.new()
var ink := Control.new()
var slip := MeshInstance3D.new()
var paint := ShaderMaterial.new()
var dots: Array[MeshInstance3D] = []

func _ready() -> void:
    process_priority = 14
    mouth.unit_size = 2.6
    mouth.max_distance = 30.
    add_child(mouth)
    brew.filled.connect(_brewed)
    if not book.is_node_ready():
        await book.ready
    book.quests.day = day
    book.quests.add(_errand)
    book.quests.add(_iron)
    page.size = DOTS
    page.disable_3d = true
    page.transparent_bg = true
    page.render_target_update_mode = SubViewport.UPDATE_DISABLED
    add_child(page)
    ink.size = DOTS
    ink.draw.connect(_write)
    page.add_child(ink)
    var quad := QuadMesh.new()
    quad.size = Vector2(WIDE, WIDE * DOTS.y / DOTS.x)
    slip.mesh = quad
    paint.shader = preload("slip.gdshader")
    paint.set_shader_parameter("page", page.get_texture())
    paint.set_shader_parameter("skin", load("res://book/yours.webp"))
    paint.render_priority = 20
    slip.material_override = paint
    slip.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    slip.visible = false
    add_child(slip)
    for i in 2:
        var dot := MeshInstance3D.new()
        var round_ := QuadMesh.new()
        round_.size = Vector2.ONE * .014
        dot.mesh = round_
        var m := ShaderMaterial.new()
        m.shader = preload("res://book/dot.gdshader")
        m.render_priority = 21
        dot.material_override = m
        dot.visible = false
        slip.add_child(dot)
        dots.append(dot)

func _process(delta: float) -> void:
    if stage("smith") == ASKED:
        practised = practised or combat.master != null and combat.master.fighting()
        drawn = drawn or combat.weapon == &"old" and combat.state == combat.HELD
    if asleep or doors.busy:
        _hide_now()
        return
    if who and (not is_instance_valid(who) or not who.is_inside_tree()):
        who = null
        up = false
    if who:
        mouth.global_position = who.global_position + Vector3.UP * 1.55
        var far := _level(who)
        if far > LEAVE or who.home:
            var g := who if folk.has("arrest") and not ends else null
            _leave()
            if g:
                law.walked_off(g)
        elif speaks > 0.:
            speaks -= delta
            if speaks <= 0.:
                who.minding = _clip(0)
                if ends:
                    had = true
                    var then: Callable = after
                    after = Callable()
                    _leave()
                    if then:
                        then.call()
    if not who:
        had = false if not _nearest(LEAVE) else had
        var best := _nearest(NEAR)
        looking = looking + delta if best and _looks_at(best) and not had else 0.
        if looking > .35:
            _greet(best)
        else:
            _pass_by(delta)
    much = move_toward(much, 1. if up else 0., delta / .22)
    slip.visible = much > 0.
    if not slip.visible:
        for i in 2:
            dots[i].visible = false
        return
    var e := smoothstep(0., 1., much)
    paint.set_shader_parameter("much", e)
    slip.scale = Vector3.ONE * lerpf(.86, 1., e)
    for i in 2:
        _hand(i)

## Someone in the street has a word for whoever walks past him, and not again for a while.
func _pass_by(delta: float) -> void:
    passing -= delta
    if passing > 0. or mouth.playing or doors.room:
        return
    passing = .25
    for p: Node3D in people.get_children():
        var lines: Array = Folk.PASSING.get(p.kind, [])
        if not lines or p.home or not p.visible or p.busy() or _level(p) > 2.6 or absf(p.global_position.y - head.global_position.y + 1.6) > 1. or not _looks_at(p):
            continue
        var now := Time.get_ticks_msec() / 1000.
        if now - passed.get(p.kind, -INF) < 150.:
            continue
        speak(p, lines.pick_random() if passed.has(p.kind) else lines[0])
        passed[p.kind] = now
        return

func _level(p: Node3D) -> float:
    var to := p.global_position - head.global_position
    return Vector2(to.x, to.z).length()

## Everybody here who has something to say.
func _nearest(within: float) -> Node3D:
    var all: Array = doors.room.seats if doors.room else people.get_children()
    var best: Node3D
    for p: Node3D in all:
        if Folk.FOLK.has(p.kind) and not p.home and p.visible and not p.scare and not p.get_meta("silent", false) and _level(p) < within and absf(p.global_position.y - head.global_position.y + 1.6) < 1.:
            within = _level(p)
            best = p
    return best

func _looks_at(p: Node3D) -> bool:
    var to := (p.global_position + Vector3.UP * 1.5 - head.global_position).normalized()
    return -head.global_basis.z.dot(to) > .86

## A guard has something to say to you, whether you look at him or not.
func arrest(g: Node3D, with: Dictionary) -> void:
    if who:
        _leave()
    who = g
    folk = with
    path.clear()
    ends = false
    after = Callable()
    over = [-1, -1]
    _say(folk.hello[0])
    _place()
    up = true
    pressed = [true, true]
    touching = [true, true]

func _greet(p: Node3D) -> void:
    if law.shuns(p):
        speak(p, Folk.HIT[2])
        had = true
        return
    who = p
    var name_: String = p.get_meta("talks", p.kind)
    folk = Folk.FOLK[name_]
    path.clear()
    ends = false
    over = [-1, -1]
    var hello: String = folk.first if folk.has("first") and not met.has(name_) else (folk.later if folk.has("later") and stage(name_) == DONE else folk.hello).pick_random()
    if folk.has("asks"):
        if stage(name_) == MADE:
            stages[name_] = DONE
            hello = folk.made
        elif stage(name_) == ASKED and _has_all():
            hello = _brings()
    met[name_] = true
    _say(hello)
    _place()
    up = true
    pressed = [true, true]
    touching = [true, true]

func _say(words: String) -> void:
    says = words
    who.minding = _clip(1)
    speaks = speak(who, words)
    _size()

## What he does while he listens, 0, and while he talks, 1. Who can be met sitting and standing brings his own.
func _clip(which: int) -> String:
    return who.get_meta("clips", folk.clips)[which]

## Said aloud, if there is a recording. How many seconds it takes.
func speak(p: Node3D, words: String) -> float:
    var spoken := Folk.voice(p.kind, words)
    mouth.stop()
    if not ResourceLoader.exists(spoken):
        return 1.2 + words.length() * .06
    mouth.stream = load(spoken)
    mouth.global_position = p.global_position + Vector3.UP * 1.55
    mouth.play()
    return mouth.stream.get_length() + .3

## The things that can be said now. Nobody asks at night whether he can sleep until evening.
func _can() -> Array:
    return _all().filter(func(l: Array) -> bool: return l[1] != "nap" or day.hour > 5.5 and day.hour < 18.)

func _all() -> Array:
    if path:
        return path[-1]
    if not folk.has("asks") or stage(who.kind) >= BROUGHT:
        return folk.says
    match stage(who.kind):
        HEARD:
            return [folk.again] + folk.says
        ASKED:
            return [folk.get("asked", folk.asks)] + folk.says
    return [folk.asks] + folk.says

func stage(name_: String) -> int:
    return stages.get(name_, OPEN)

## He has brought it all. What they say to that.
func _brings() -> String:
    stages[who.kind] = BROUGHT
    if folk.has("pays"):
        stages[who.kind] = DONE
        for kind: StringName in folk.get("needs", {}):
            book.things.give(kind)
        book.coins += folk.pays
        book.chink()
    return folk.brought_own if owned and folk.has("brought_own") else folk.brought

## What he gives you to do it with.
func _lend() -> void:
    for kind: StringName in folk.get("lends", []):
        if kind == &"bow":
            owned = book.archery.owns()
            if not owned:
                book.archery.receive()
        elif book.things.List.KINDS[kind].has("arm"):
            combat.receive(kind)
        else:
            book.things.bag[kind] = book.things.bag.get(kind, 0) + 1
            book.things.changed.emit()

## Everything that was asked for, in the bag or in the hands.
func _has_all() -> bool:
    if folk.has("proof"):
        return proofs.get(folk.proof, false)
    for kind: StringName in folk.needs:
        if book.things.has(kind) < folk.needs[kind]:
            return false
    return true

## For the book: what Marta asked for, and how far it is.
func _errand() -> Dictionary:
    var now := stage("herbalist")
    if now == OPEN:
        return {}
    var needs: Dictionary = Folk.FOLK.herbalist.needs
    var steps := []
    for kind: StringName in needs:
        var has: int = needs[kind] if now > ASKED else mini(needs[kind], book.things.has(kind))
        steps.append(["Pick %s (%d of %d)" % [kind, has, needs[kind]], has >= needs[kind]])
    if now > ASKED or steps.all(func(s: Array) -> bool: return s[1]):
        steps.append(["Bring them to Marta", now > ASKED])
    if now > ASKED:
        steps.append(["Brew the draught at her bench", now > BROUGHT])
    return {"name": "Something for the pain", "who": "Marta, at the potion shop", "done": now >= MADE, "steps": steps,
        "about": "Marta can help with your head, but she is out of herbs. Poppies grow down the south road, by the lake. Chamomile grows all over town."}

## And Bohdan.
func _iron() -> Dictionary:
    var now := stage("smith")
    if now < ASKED:
        return {}
    var done := now == DONE
    var many: int = Folk.FOLK.smith.needs[&"iron"]
    var has: int = many if done else mini(many, book.things.has(&"iron"))
    var steps := [["Take the old sword from your left hip", drawn or done]]
    if practised or not done:
        steps.append(["Practise at the ring, if you want to", practised])
    steps.append(["Get the iron bars (%d of %d)" % [has, many], has == many])
    if has == many:
        steps.append(["Bring them to Bohdan", done])
    return {"name": "Bohdan's iron", "who": "Bohdan, at the smithy", "done": done, "steps": steps,
        "about": "Bohdan took two boxes of iron off his cart to make room for you. They are still out there. Take the path north out of town. They're on the right, a little way past the glade."}

func _brewed() -> void:
    if stage("herbalist") not in [ASKED, BROUGHT]:
        return
    stages["herbalist"] = MADE
    had = false
    if who and up and who.kind == "herbalist":
        stages["herbalist"] = DONE
        path.clear()
        over = [-1, -1]
        _say(folk.made)

# As tall as what has to go on it, with its top where it was.
func _size() -> void:
    var was := tall
    tall = maxf(184. + 60. * _lines().size() + 20. + LINE * _can().size() + 40., 440.)
    if not is_equal_approx(tall, was):
        page.size = Vector2i(DOTS.x, int(tall))
        ink.size = page.size
        (slip.mesh as QuadMesh).size.y = WIDE * tall / DOTS.x
        slip.position -= slip.basis.y.normalized() * (tall - was) / 2. * WIDE / DOTS.x
        paint.set_shader_parameter("tall", tall / DOTS.x)
    page.render_target_update_mode = SubViewport.UPDATE_ONCE
    ink.queue_redraw()

func _leave() -> void:
    if who:
        who.minding = ""
    who = null
    up = false
    looking = 0.
    if not ends:
        mouth.stop()
    ends = false

func _hide_now() -> void:
    slip.visible = false
    much = 0.
    for i in 2:
        if over[i] >= 0:
            hands.points[i] = false
        over[i] = -1

# Beside them on the right, a little lower than the eyes, and turned to you.
func _place() -> void:
    var eye := head.global_position
    var to := who.global_position - eye
    to.y = 0.
    to = to.normalized()
    var side := to.cross(Vector3.UP)
    var at := eye + (to + side * .56).normalized() * OUT + Vector3.DOWN * .17
    slip.global_transform = Transform3D(Basis.looking_at(at - eye, Vector3.UP), at)
    slip.position -= slip.basis.y.normalized() * (tall - DOTS.y) / 2. * WIDE / DOTS.x

# ------------------------------------------------------------------ what is on it

func _lines() -> PackedStringArray:
    var out := PackedStringArray()
    var line := ""
    for word in says.split(" "):
        if line and Pen.wide(line + " " + word, "text", 56) > 840.:
            out.append(line)
            line = word
        else:
            line = word if line.is_empty() else line + " " + word
    out.append(line)
    return out

func _answer(i: int) -> Rect2:
    var n: int = _can().size()
    return Rect2(68., tall - 40. - LINE * (n - i), DOTS.x - 136., LINE - 6.)

func _write() -> void:
    if folk.is_empty():
        return
    Pen.write(ink, Vector2(76., 104.), folk.name, "title", 66, Pen.RED)
    var y := 184.
    for line in _lines():
        Pen.write(ink, Vector2(76., y), line, "text", 56)
        y += 60.
    var top := _answer(0).position.y - 14.
    ink.draw_line(Vector2(76., top), Vector2(DOTS.x - 76., top), Color(Pen.INK, .55), 2., true)
    var can := _can()
    for i: int in can.size():
        var r := _answer(i)
        var on: bool = i in over
        if on:
            ink.draw_rect(r, Color(.62, .36, .08, .20))
        ink.draw_circle(Vector2(r.position.x + 24., r.get_center().y), 8.5, Pen.INK, true, -1., true)
        ink.draw_circle(Vector2(r.position.x + 24., r.get_center().y), 6.5, Pen.RED if on else Pen.GOLD, true, -1., true)
        Pen.write(ink, Vector2(r.position.x + 54., r.get_center().y + 17.), _label(can[i]), "bold", 52, Pen.RED if on else Pen.INK)

# ------------------------------------------------------------------ hands

func _hand(i: int) -> void:
    var dot := dots[i]
    var free: bool = carry.seen[i] and carry.holds[i] == &"" and up and much > .7
    var found := -1
    var on := false
    var touch := false
    if free:
        var way: Vector3 = -(carry.controllers[i].global_basis.orthonormalized() * (hands.grip_to_forward[i] as Basis)).z
        var turn := slip.global_transform.affine_inverse()
        var tip: Vector3 = turn * hands.tip(i)
        var w := turn.basis * way
        var close := tip.z < .05 and tip.z > -.08
        var p := tip if close else (tip - w * (tip.z / w.z) if w.z < -.08 and tip.z > 0. else Vector3.INF)
        var half := Vector2(WIDE, WIDE * tall / DOTS.x) / 2.
        if absf(p.x) < half.x and absf(p.y) < half.y:
            on = true
            touch = close and tip.z < .010
            dot.position = Vector3(p.x, p.y, .003)
            var at := Vector2(p.x + half.x, half.y - p.y) / WIDE * DOTS.x
            for k: int in _can().size():
                if _answer(k).has_point(at):
                    found = k
    if on or over[i] != -1:
        hands.points[i] = on
    dot.visible = on
    if found != over[i]:
        over[i] = found
        if found >= 0:
            carry.buzz(i, .10, .015)
        page.render_target_update_mode = SubViewport.UPDATE_ONCE
        ink.queue_redraw()
    if not on:
        hands.points[i] = false
        pressed[i] = true
        touching[i] = true
        return
    var trigger: float = carry.controllers[i].get_float(&"trigger")
    var now := trigger > (.35 if pressed[i] else .6)
    var fresh: bool = now and not pressed[i] or touch and not touching[i]
    pressed[i] = now
    touching[i] = touch
    (dot.material_override as ShaderMaterial).set_shader_parameter("press", trigger)
    if fresh and found >= 0:
        carry.buzz(i, .35, .03)
        _pick(_can()[found])

func _label(line: Array) -> String:
    return line[0].replace("(%d)" % Folk.BED, "(free)") if _cost() == 0 else line[0]

## For the first nights a bed is a kindness.
func _cost() -> int:
    return 0 if day.days < Folk.FREE else Folk.BED

func _pick(line: Array) -> void:
    if ends:
        return
    match line[1]:
        "back":
            path.pop_back()
            over = [-1, -1]
            _size()
        "bye":
            if path and folk.has("asks") and stage(who.kind) == ASKED and _has_all():
                path.clear()
                over = [-1, -1]
                _say(_brings())
                return
            had = true
            _leave()
        "trade":
            _trade()
        "bed":
            _sleep(Folk.WAKES)
        "nap":
            _sleep(Folk.DUSK)
        "fine":
            var g := who
            ends = true
            if law.pays():
                _say(Folk.GUARD.paid)
                after = law.goes.bind(g)
            else:
                _say(Folk.GUARD.taken)
                after = law.jail
        "jail":
            ends = true
            _say(Folk.GUARD.taken)
            after = law.jail
        "refuse":
            var g := who
            _leave()
            law.refused(g)
        _:
            var then: Variant = line[2] if line.size() > 2 else null
            var words: String = line[1]
            if then is Array:
                path.append(then)
                if folk.has("asks") and line == folk.asks and not folk.has("again"):
                    stages[who.kind] = ASKED
                over = [-1, -1]
            elif then in ["yes", "no"]:
                path.clear()
                over = [-1, -1]
                stages[who.kind] = ASKED if then == "yes" else HEARD
                if then == "yes":
                    _lend()
                    if owned and folk.has("own"):
                        words = folk.own
            _say(words)
            ends = then is String and then == "bye"

## What they have to sell. It is all there again the next morning.
func stock(kind: String) -> Dictionary:
    if not stocks.has(kind) or stocks[kind].day != day.days:
        var left: Dictionary = stocks[kind].left if stocks.has(kind) else {}
        var sells: Dictionary = folk.sells.duplicate()
        if folk.has("after") and stage(who.kind) == DONE:
            sells.merge(folk.after)
        for k: StringName in sells:
            left[k] = maxi(left.get(k, 0), sells[k])
        stocks[kind] = {"day": day.days, "left": left}
    return stocks[kind].left

func _trade() -> void:
    _hide_now()
    who.minding = _clip(0)
    speaks = 0.
    book.trade_with(folk, stock(who.kind))
    await book.closed
    if who:
        _say(["Anything else?", "Is that all?"].pick_random())
        _place()

func _sleep(until: float) -> void:
    if book.coins < _cost():
        _say("You don't have enough for a bed. Come back when you do.")
        return
    if _cost():
        book.coins -= _cost()
        book.chink()
    asleep = true
    doors.busy = true
    _leave()
    had = true
    await doors.fade(1.)
    day.skip_to(until)
    life.wounds = 0.
    await get_tree().create_timer(1.4).timeout
    await doors.settle()
    await doors.fade(0.)
    doors.busy = false
    asleep = false
