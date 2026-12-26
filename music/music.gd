extends AudioStreamPlayer
## The tunes that play in the background, one after the other for ever, with a moment of quiet between them. They go on
## while the book is open.

const TUNES := ["piper", "eldenwood"]
const LOUD := -13. # decibels
const FIRST := 25. # seconds before it begins
const QUIET := 12. # and between two tunes

var next := 0
var wait := FIRST

var hushed := false # somewhere it has no business to be

func hush(on: bool) -> void:
    hushed = on

func _ready() -> void:
    add_to_group(&"music")
    volume_db = LOUD
    ResourceLoader.load_threaded_request(_path())

func _path() -> String:
    return "res://music/%s.res" % TUNES[next]

func _process(delta: float) -> void:
    volume_db = move_toward(volume_db, LOUD - (45. if hushed else 0.), delta * 25.)
    if playing:
        return
    wait -= delta
    if wait > 0. or ResourceLoader.load_threaded_get_status(_path()) != ResourceLoader.THREAD_LOAD_LOADED:
        return
    stream = ResourceLoader.load_threaded_get(_path())
    play()
    wait = QUIET
    next = (next + 1) % TUNES.size()
    ResourceLoader.load_threaded_request(_path())
