extends RefCounted
## Every number that decides how the fighting feels, in one place. Metres, seconds, radians, kilograms.

# --- The sword in your hand
const TILT := .33 # how far the blade leans forward of the line through your fist
const HAND_PULL := 46. # how tightly the grip follows your hand
const TURN_PULL := 40. # how tightly the blade follows your wrist
const LEAD := .80 # 1 has no lag at all, 0 drags like it is under water
const HAND_FORCE := 420. # most it can be sped up, in m/s²
const WRIST_ONE := 270. # how hard one hand can turn it, in rad/s². Lower is heavier
const WRIST_TWO := 460. # and two hands
const MASS := 2.2
const INERTIA := .22
const STEADY_TWO := 1.6 # how much harder it is to knock aside in two hands
const REACH := .15 # how near the grip a hand has to be to take it
const SECOND := .16 # and the second hand to join

# --- What happens when things meet
const THICK := .044 # two blades meet when they are this near. Real ones would be .03
const BOUNCE := .22
const RUB := .30
const TOUCH := .8 # slower than this makes no sound
const CUT := 3.6 # how fast the blade must land on somebody to count
const CUT_ARC := .55 # and how far it must have swung before that
const SWISH := 7.5 # how fast the tip has to be to hiss

# --- Him
const STAND_OFF := 1.90 # how far away he likes to be
const HITS_AT := 1.24 # and how near he has to be to land one
const TOO_CLOSE := 1.05
const GIVES := .40 # how fast he backs away when you step in
const GIVES_CLOSE := 1.1 # and when you are right on top of him
const WALK := 1.35
const CIRCLE := .42
const REST := [.7, 1.9] # between his attacks
const WIND_UP := .58 # raising the sword: what you read
const HANG := .10 # and holding it there
const SWING := .235 # from there until it lands
const FOLLOW := .13
const RECOVER := .50
const LUNGE := .72 # how far he can come in with it. Step back further than that and he misses
const BEAT := 1.9 # meet his blade moving at least this fast against it and you throw it aside
const CHECKED := .42 # how long a plain block stops him
const REELING := 1.25 # and how long one thrown aside
const SEES := .13 # before he answers a blow of yours
const PARRIES := .60 # how many of them he tries to stop
const RIPOSTE := .45 # how often he hits straight back after that
const HIS_WRIST := 520.
const HIS_HAND := 520.
