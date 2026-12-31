extends Node3D
## Havel the carter sits at the inn: his mare has been taken from outside. She is tied to a post at the camp across the lake.
## One can creep in by night and pull the knot open, or have it out with the three men. Once somebody is on her back they
## all know. When she is back Havel stands before the inn.

const Horse := preload("horse.gd")
const Tether := preload("tether.gd")
const Torch := preload("res://things/torch.gd")
const Person := preload("res://people/person.gd")
# From their fire: the post, how it is turned, the mare and which way she looks. Her way out to the north is free.
const POST := [Vector2(12.45, 6.75), -.55]
const HERS := [Vector2(11.25, 8.25), PI]
const COAT := Vector3(3.1, 3.0, 2.85) # a grey
const BIG := .96
# With her to look after, whoever walks up and down at the camp goes round all of it.
const BEAT := [Vector2(-8.5, 3.5), Vector2(-9., -5.), Vector2(-3., -10.5), Vector2(8.6, -7.6), Vector2(9.2, 5.), Vector2(7.6, 10.6), Vector2(-1., 9.5)]
const INN := Vector2(-66.5, 383.) # before its door
const HAVEL := [Vector2(-64.2, 380.6), .25] # where he stands there
const REST := [Vector2(-84.6, 387.4), PI / 2. + .15] # and she, afterwards
const HERE := 20. # how near to the door she has to be
const DARK := [20.1, 5.2] # between these a torch burns on her post
const TORCH := Transform3D(Basis(Vector3(1, 0, 0), Vector3(0, .985, -.17), Vector3(0, .17, .985)), Vector3(-.004, 1.27, -.030))
const COMES := 95. # and from how far off he has heard her

@export var world: Node3D
@export var head: Node3D
@export var hands: Node3D
@export var carry: Node3D
@export var combat: Node3D
@export var doors: Node3D
@export var people: Node3D
@export var horses: Node3D
@export var ride: Node3D
@export var camp: Node3D
@export var life: Node3D
@export var talk: Node3D
@export var law: Node3D
@export var book: Node3D
@export var things: Node3D

var mare: Node3D
var tether: Node3D
var havel: Node3D # while he is outside
var found := false
var loose := false
var known := false # they have seen who took her
var back := false
var torch: RefCounted # the one on the post,
var night := -1 # and the night that it was put there

func _ready() -> void:
    life.fell.connect(_lost)
    if not book.is_node_ready():
        await book.ready
    book.quests.add(_tell)

func _process(_delta: float) -> void:
    var stage: int = talk.stage("carter")
    if stage < talk.ASKED:
        return
    if not mare:
        _begins()
    var at := Vector2(head.global_position.x, head.global_position.z)
    var inn := at.distance_to(INN)
    if stage == talk.ASKED:
        _goes(inn)
        return
    mare.tied = true # she is Havel's
    if havel and (doors.room or inn > 70.) and not talk.who:
        # Back at his table, and she is by the trough.
        havel.queue_free()
        havel = null
        doors.away.erase("carter")
        mare.global_position = Vector3(REST[0].x, 0, REST[0].y)
        mare.rotation.y = REST[1]
        mare.stall = mare.transform
        mare.left_at = NAN
        mare.settled = false
        if tether:
            tether.queue_free()
            tether = null
            camp.around = camp.ROUND
            camp.walks(camp.BEAT)

func _begins() -> void:
    var p: Vector3 = camp.spot(HERS[0])
    mare = Horse.new()
    mare.world = world
    mare.player = head
    mare.stays = true
    horses.add_child(mare)
    mare.global_position = Vector3(p.x, 0, p.z)
    mare.rotation.y = HERS[1]
    mare.setup(COAT, true, BIG)
    mare.paints[0].set_shader_parameter("grey", .92)
    mare.hoof.connect(ride.trod)
    mare.tied = true
    tether = Tether.new()
    for name_: String in ["world", "head", "carry", "combat", "hands", "doors"]:
        tether.set(name_, get(name_))
    tether.horse = mare
    add_child(tether)
    p = camp.spot(POST[0])
    tether.global_position = Vector3(p.x, -200., p.z)
    tether.rotation.y = POST[1]
    tether.opened.connect(func() -> void:
        loose = true
        mare.tied = false
        mare.next_word = randf_range(3., 9.))
    camp.around = camp.ROUND + [[POST[0], .25], [HERS[0], 1.25]]
    camp.walks(BEAT)
    camp.anew()

func _goes(inn: float) -> void:
    if tether.global_position.y < -100.:
        var y: float = world.height_at(tether.global_position.x, tether.global_position.z)
        if not is_nan(y):
            tether.global_position.y = y
            tether.now.clear()
    _burns()
    var off: float = head.global_position.distance_to(camp.global_position)
    found = found or off < 34.
    var up: bool = ride.horse == mare
    if up and not known and off < 60.:
        known = true
        camp.robbed()
    # She is theirs no longer once she is this far away.
    if loose and mare.global_position.distance_to(camp.global_position) > 60.:
        mare.stall = mare.transform
    var hers := Vector2(mare.global_position.x, mare.global_position.z).distance_to(INN)
    if not havel and up and inn < COMES and not doors.room:
        _comes_out()
    elif havel and hers > COMES + 30. and inn > 60.:
        havel.queue_free()
        havel = null
        doors.away.erase("carter")
    back = loose and hers < HERE
    # Not from the saddle.
    talk.proofs["mare"] = back and not up
    if havel:
        havel.set_meta("silent", not talk.proofs.mare)

## One torch a night. Whoever takes it off the post can have it.
func _burns() -> void:
    var dark: bool = world.hour > DARK[0] or world.hour < DARK[1]
    if torch and (torch.hand >= 0 or not torch.node or not torch.node.get_parent()):
        torch = null
    if torch and (not dark or loose and mare.ridden and tether.global_position.distance_to(head.global_position) > 60.):
        things.out.erase(torch)
        torch.node.queue_free()
        torch = null
    var tonight: int = camp.day.days if world.hour > 12. else camp.day.days - 1
    if not dark or tonight == night or loose or tether.global_position.y < -100. or camp.living().is_empty():
        return
    night = tonight
    torch = things.stand(&"torch", tether.global_transform * TORCH)
    torch.node.add_child(Torch.new())

func _comes_out() -> void:
    havel = Person.new()
    people.add_child(havel)
    havel.position = Vector3(HAVEL[0].x, 0, HAVEL[0].y)
    havel.rotation.y = HAVEL[1]
    havel.hours = Vector2(-1., 25.)
    havel.setup("carter", world, head)
    havel.learn()
    havel.stands(true)
    havel.play("idle")
    havel.law = law
    havel.set_meta("clips", ["idle", "idle"])
    doors.away["carter"] = true

## Knocked down on the way: the men from the camp have her again.
func _lost() -> void:
    if not mare or talk.stage("carter") != talk.ASKED or back:
        return
    await get_tree().create_timer(1.6).timeout
    var p: Vector3 = camp.spot(HERS[0])
    mare.position = Vector3(p.x, 0, p.z)
    mare.rotation.y = HERS[1]
    mare.stall = mare.transform
    mare.home()
    mare.tied = true
    tether.tie()
    loose = false
    known = false

func _tell() -> Dictionary:
    var stage: int = talk.stage("carter")
    if stage < talk.ASKED:
        return {}
    var done: bool = stage == talk.DONE
    return {"name": "Havel's mare", "who": "Havel, at the inn", "done": done,
        "about": "Somebody took Havel's mare in the night, and without her he can't work. There are three men in a camp on the far side of the lake, and one of them has a bow. Go after dark, or fight them for her.",
        "steps": [["Find the camp across the lake", found or loose or done], ["Pull the knot open", loose or done], ["Ride her back to the inn", back or done], ["Talk to Havel", done]]}
