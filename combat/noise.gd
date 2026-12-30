extends Node3D
## Plays short sounds in the world, a few at a time.

const HAVE := {"clack": 6, "knock": 4, "thump": 4, "straw": 4, "struck": 3, "swish": 4, "drop": 2, "grab": 0,
    "loose": 4, "creak": 6, "nock": 2, "fly": 3, "stick": 4, "wood": 3, "earth": 2, "clatter": 2, "draw_arrow": 2, "cut": 4, "bite": 3, "chew": 3, "gulp": 2, "clang": 5, "scrape": 3, "scratch": 4, "pin": 3, "fall": 2, "snap": 2, "bolt": 0}
var sounds := {}
var voices: Array[AudioStreamPlayer3D] = []

func _ready() -> void:
    for kind: String in HAVE:
        var n: int = HAVE[kind]
        var names := range(n).map(func(i: int): return "%s_%d" % [kind, i]) if n else [kind]
        sounds[kind] = names.map(func(s: String): return load("res://combat/sound/%s.wav" % s))
    for i in 10:
        var v := AudioStreamPlayer3D.new()
        v.unit_size = 3.
        v.max_distance = 60.
        v.attenuation_filter_cutoff_hz = 20500.
        add_child(v)
        voices.append(v)

func play(kind: String, where: Vector3, loud := 1., pitch := 1.) -> void:
    var best := voices[0]
    for v in voices:
        if not v.playing:
            best = v
            break
        if v.get_playback_position() > best.get_playback_position():
            best = v
    best.stream = sounds[kind].pick_random()
    best.global_position = where
    best.volume_db = linear_to_db(loud) + 2.
    best.pitch_scale = pitch * randf_range(.95, 1.06)
    best.play()
