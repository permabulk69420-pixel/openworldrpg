extends Node3D
## What is heard in the town besides the wind and the water. A few players are shared out among all the places
## that make a sound, and each place calls now and then while the player is near enough.

const SOUND := "res://world/sound/%s.wav"
## name: [how many recordings, seconds between calls, how far it carries, loudness]
const KINDS := {
    "hen": [5, Vector2(4, 16), 32., -9.],
    "cock": [1, Vector2(45, 120), 170., 0.],
    "sheep": [1, Vector2(9, 40), 95., -5.],
    "dog": [2, Vector2(30, 90), 200., -6.],
    "daw": [3, Vector2(6, 22), 120., -8.],
    "creak": [3, Vector2(1.5, 5), 32., -10.],
    "bell": [1, Vector2(230, 420), 420., 0.],
}

class Place:
    var kind: String
    var at: Vector3
    var due: float

var places: Array[Place] = []
var players: Array[AudioStreamPlayer3D] = []
var sounds := {}
var time := 0.

func start(list: Array) -> void:
    for kind: String in KINDS:
        sounds[kind] = range(KINDS[kind][0]).map(func(i: int): return load(SOUND % (kind if kind == "bell" else "%s_%d" % [kind, i])))
    for i: Array in list:
        var p := Place.new()
        p.kind = i[0]
        p.at = i[1]
        p.due = randf() * KINDS[p.kind][1].x
        places.append(p)
    for i in 7:
        var player := AudioStreamPlayer3D.new()
        player.attenuation_filter_db = -14.
        add_child(player)
        players.append(player)

func _process(delta: float) -> void:
    time += delta
    var ear := get_viewport().get_camera_3d()
    if not ear:
        return
    for p in places:
        if time < p.due:
            continue
        var kind: Array = KINDS[p.kind]
        p.due = time + randf_range(kind[1].x, kind[1].y)
        if p.at.distance_to(ear.global_position) > kind[2]:
            continue
        for player in players:
            if player.playing:
                continue
            player.global_position = p.at + Vector3(randf_range(-2, 2), 0, randf_range(-2, 2))
            player.stream = sounds[p.kind].pick_random()
            player.max_distance = kind[2]
            player.unit_size = kind[2] * .09
            player.volume_db = kind[3] + randf_range(-3, 1)
            player.pitch_scale = 1. if p.kind == "bell" else randf_range(.92, 1.08)
            player.play()
            break
        return
