extends Node3D
## Doors that lead somewhere. Take the ring in your hand and keep hold of it for a moment: it goes dark, and you are on
## the other side. The room is fetched while you walk up to the door.

const HOLD := .45 # how long the ring has to be held
const NEAR := .15 # how near a hand has to be
const FETCH := 14. # a room is loaded within this distance
const DROP := 45. # and forgotten beyond this one
const DARK := .22
const LEAST := .9 # seconds it stays dark on the other side,
const LONGEST := 4. # and how long at most, if it is slow to come to rest
const BIG := .075 # the ring, to the middle of its bar
const THIN := .011
const AWAY := Vector3(0, -400, 0) # where rooms are put, far below the valley

@export var world: Node3D
@export var people: Node3D
@export var player: Node3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var combat: Node3D

class Door:
    var room: String
    var ring: Vector3 # the middle of it as it hangs
    var out: Vector3 # the way it faces
    var iron: MeshInstance3D
    var swing := 0. # how far it is lifted from the door
    var stand: Vector3 # where you are when you have come out of it
    var look: Vector3 # and which way you look then, if it is not away from the door

var outside: Array[Door] = []
var inside: Door
var further: Array[Door] = [] # those that lead from this room into another, and
var back: Array[String] = [] # the rooms you have come through to get here
var room: Node3D
var hand := -1
var door: Door
var held := 0.
var near: Array[bool] = [false, false]
var asked := {}
var kept := {} # rooms that are loaded, by name
var dark: MeshInstance3D
var shade := 0.
var busy := false
var riding := false # nobody goes in on a horse
var locks: Node3D # locks.gd, which knows what is locked and who has gone home
var voice: AudioStreamPlayer
var away := {} # guests who have gone out
signal went(where: String)

func _ready() -> void:
    process_priority = 12
    for d: Dictionary in world.far.get_meta("doors", []):
        var o := Door.new()
        o.room = d.room
        o.ring = d.ring
        o.out = d.out
        o.stand = d.stand
        outside.append(o)
        o.iron = _iron(self)
    voice = AudioStreamPlayer.new()
    voice.max_polyphony = 2
    add_child(voice)
    dark = MeshInstance3D.new()
    var quad := QuadMesh.new()
    quad.size = Vector2(3, 3)
    dark.mesh = quad
    var m := ShaderMaterial.new()
    m.shader = preload("shaders/dark.gdshader")
    m.render_priority = 127
    dark.material_override = m
    dark.position.z = -.28
    dark.visible = false
    head.add_child(dark)

func _process(delta: float) -> void:
    var here: Array[Door] = []
    if room:
        here.append(inside)
        here.append_array(further)
    else:
        here.assign(outside)
    for d in here:
        if d != inside:
            var away: float = d.ring.distance_to(head.global_position)
            if away < FETCH:
                _fetch(d.room)
            elif away > DROP and kept.has(d.room):
                kept.erase(d.room)
                asked.erase(d.room)
    for d in here:
        d.iron.visible = d.ring.distance_to(head.global_position) < FETCH
        if d.iron.visible:
            _swing(d, delta)
    if busy or riding:
        return
    if hand >= 0:
        if not carry.closed[hand] or carry.at(hand).distance_to(door.ring) > .45:
            _release()
            return
        held += delta
        _hold()
        if held > HOLD:
            if room or ResourceLoader.exists(_path(door.room)) and not (locks and locks.bars(door.room)):
                _go()
            else:
                _locked()
        return
    for i in 2:
        var found: Door
        if carry.seen[i] and carry.holds[i] == &"":
            for d in here:
                if carry.at(i).distance_to(d.ring) < NEAR:
                    found = d
        if found and not near[i]:
            carry.buzz(i, .12, .02)
        near[i] = found != null
        if found and carry.just[i]:
            hand = i
            door = found
            held = 0.
            carry.holds[i] = &"door"
            found.swing = maxf(found.swing, .35)
            carry.buzz(i, .4, .05)
            _sound("latch")
            _hold()
            return

# The fingers go through the ring from outside.
func _hold() -> void:
    var frame := door.iron.global_basis
    var x := frame.y
    var y := frame.x * (1. if hand == 0 else -1.)
    combat.hold(hand, "ring", Transform3D(Basis(x, y, x.cross(y)), door.iron.global_position - frame.y * BIG))

func _iron(parent: Node3D) -> MeshInstance3D:
    var node := MeshInstance3D.new()
    var hoop := TorusMesh.new()
    hoop.inner_radius = BIG - THIN
    hoop.outer_radius = BIG + THIN
    hoop.rings = 28
    hoop.ring_segments = 10
    # Upright, with its own middle at zero.
    var st := SurfaceTool.new()
    st.append_from(hoop, 0, Transform3D(Basis(Vector3.RIGHT, PI / 2.), Vector3.ZERO))
    node.mesh = st.commit()
    var m := ShaderMaterial.new()
    m.shader = preload("shaders/iron.gdshader")
    node.material_override = m
    node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    parent.add_child(node)
    return node

# It hangs from its top, follows the hand that holds it, and falls back when it is let go.
func _swing(d: Door, delta: float) -> void:
    var top := d.ring + Vector3.UP * BIG
    var to := 0.
    if d == door:
        var pull: Vector3 = carry.at(hand) - top
        to = clampf(atan2(pull.dot(d.out), maxf(-pull.y, .02)), .35, 1.35)
    d.swing = lerpf(d.swing, to, 1. - exp(-delta * (18. if d == door else 9.)))
    var down := (Vector3.DOWN * cos(d.swing) + d.out * sin(d.swing)).normalized()
    var side := Vector3.UP.cross(d.out)
    d.iron.global_transform = Transform3D(Basis(side, -down, side.cross(-down)), top + down * BIG)
    (d.iron.material_override as ShaderMaterial).set_shader_parameter("shade", world.light_at(d.ring + d.out * .2))

func _sound(what: String) -> void:
    voice.stream = load("res://world/sound/%s.wav" % what)
    voice.volume_db = -5.
    voice.play()

func _release() -> void:
    if hand >= 0:
        carry.holds[hand] = &""
    hand = -1
    door = null

## It is locked, or nobody has built what is behind it yet: it gives a little and goes no further.
func _locked() -> void:
    carry.buzz(hand, .8, .06)
    combat.noise.play("knock", door.ring, .7, .7)
    _release()

func _path(name_: String) -> String:
    return "res://world/rooms/%s.scn" % name_

func _fetch(name_: String) -> void:
    if not asked.has(name_) and ResourceLoader.exists(_path(name_)):
        asked[name_] = true
        ResourceLoader.load_threaded_request(_path(name_))

func fade(to: float) -> void:
    var from := shade
    var t := 0.
    while t < DARK:
        t += get_process_delta_time()
        shade = lerpf(from, to, minf(t / DARK, 1.))
        dark.visible = shade > .004
        (dark.material_override as ShaderMaterial).set_shader_parameter("much", shade)
        await get_tree().process_frame

## Stay in the dark until the place has come to rest. The first frames that show something new are slow ones.
func settle() -> void:
    var t := 0.
    var calm := 0
    while t < LONGEST and (t < LEAST or calm < 8 or not room and not world.settled()):
        await get_tree().process_frame
        var took := get_process_delta_time()
        t += minf(took, .1)
        calm = calm + 1 if took < .034 else 0

func _go() -> void:
    busy = true
    var through := door
    carry.buzz(hand, .6, .08)
    _sound("door")
    await fade(1.)
    _release()
    if room and through != inside:
        back.append(inside.room)
        _leave()
        await _go_in(through)
    elif back:
        # Up again, into the room above.
        var from := inside.room
        _leave()
        var up: String = back.pop_back()
        await _go_in(outside.filter(func(o: Door): return o.room == up)[0])
        for d in further:
            if d.room == from:
                _stand(d.stand, d.look)
    elif room:
        _come_out()
    else:
        await _go_in(through)
    await settle()
    await fade(0.)
    busy = false

func _go_in(through: Door) -> void:
    _fetch(through.room)
    if not kept.has(through.room):
        while ResourceLoader.load_threaded_get_status(_path(through.room)) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
            await get_tree().process_frame
        kept[through.room] = ResourceLoader.load_threaded_get(_path(through.room))
    room = kept[through.room].instantiate()
    room.position = AWAY
    get_parent().add_child(room)
    var places: Dictionary = room.places
    inside = Door.new()
    inside.room = through.room
    inside.ring = room.to_global(room.spot(places.door.ring))
    inside.out = Vector3(places.door.faces[0], places.door.faces[1], places.door.faces[2])
    inside.stand = through.stand
    inside.iron = _iron(room)
    for d: Dictionary in places.get("doors", []):
        var o := Door.new()
        o.room = d.room
        o.ring = room.to_global(room.spot(d.ring))
        o.out = room.spot(d.faces)
        o.stand = room.to_global(room.spot(d.stand))
        o.look = room.spot(d.look)
        o.iron = _iron(room)
        further.append(o)
    # The world waits outside.
    world.stay_behind(head)
    world.set_process(false)
    world.process_mode = Node.PROCESS_MODE_DISABLED
    people.visible = false
    people.process_mode = Node.PROCESS_MODE_DISABLED
    world.indoors = room
    for guest: Dictionary in places.get("guests", []):
        if away.has(guest.who) or locks and locks.gone(through.room, guest.who):
            continue
        room.seat(guest.who, room.spot(guest.at), guest.faces, guest.does, head)
    _stand(room.to_global(room.spot(places.door.stand)), inside.out)
    room.chat = room.Folk.CHAT.get(through.room, [])
    room.enter(head)
    if places.has("pit"):
        var pit: Node3D = preload("res://pit/pit.gd").new()
        pit.doors = self
        pit.room = room
        pit.head = head
        pit.hands = hands
        pit.player = player
        pit.carry = carry
        pit.combat = combat
        pit.life = get_tree().get_first_node_in_group(&"life")
        room.add_child(pit)
    went.emit(through.room)

## Out of a room and not into the world.
func _leave() -> void:
    room.leave()
    world.indoors = null
    further.clear()
    room.queue_free()
    room = null

func _come_out() -> void:
    further.clear()
    room.leave()
    world.indoors = null
    world.come_back(head)
    world.process_mode = Node.PROCESS_MODE_INHERIT
    world.set_process(true)
    people.visible = true
    people.process_mode = Node.PROCESS_MODE_INHERIT
    var to := inside
    room.queue_free()
    room = null
    var d: Door = outside.filter(func(o: Door): return o.room == to.room)[0]
    _stand(d.stand, d.out)
    inside = null
    went.emit("")

## Put the player there, looking that way, wherever in his own room he stands.
func _stand(where: Vector3, way: Vector3) -> void:
    var from := player.global_transform
    var look := -head.global_basis.z
    var turn := atan2(-way.x, -way.z) - atan2(-look.x, -look.z)
    player.rotate_y(turn)
    var off := head.global_position - player.global_position
    player.global_position = where - Vector3(off.x, 0, off.z) + Vector3.UP * .03
    player.velocity = Vector3.ZERO
    player.travel = Vector3.ZERO
    carry.yaw = NAN
    # What he has in his hands comes with him.
    combat.felt.clear()
    if combat.state == combat.HELD:
        combat.sword.place(player.global_transform * from.affine_inverse() * combat.sword.goal)
