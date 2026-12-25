extends RefCounted
## Somebody far off moves as well with fewer poses a second, and every pose of a whole skeleton costs time.

static func keep(clips: AnimationPlayer, away: float, delta: float) -> void:
    var every := 1 if away < 22. else (2 if away < 45. else 4)
    if every == 1:
        clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE
        return
    clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
    if (Engine.get_process_frames() + clips.get_instance_id() % 7) % every == 0:
        clips.advance(delta * every)
