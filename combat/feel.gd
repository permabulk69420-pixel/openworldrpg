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
const HOME := 10. # and on your head for it to be over: the one from above does, and those that catch your neck from the side do not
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

# --- One cut after another. Every one has to be stopped, but only the last can be thrown aside
const NEXT := .62 # of the first wind-up, for the ones in between
const LAST := .92 # and for the last, so that it can be told from them
const GATHERS := .13 # after a block, before he goes on
const COMES_ON := .80 # further than this beyond where he likes to stand and he lets it be

# --- His whole weight in it: it goes through a sword held in its way
const HEAVY_WIND := 1.02
const HEAVY_HANG := .17
const HEAVY_LUNGE := .30 # more than an ordinary cut
const HEAVY_HEFT := 9.
const HEAVY_COSTS := 2.3 # how much longer than usual he takes to recover from it
const HEAVY_STOPPED := .95 # and how long a shield stops him

const HARDENED := 1.15 # seconds after a good hit in which another does not stop him again
const HIS_WRIST := 520.
const HIS_HAND := 520.

# --- The bow. How it nocks, draws and shoots is taken from Oasis
const BRACE := .155 # from the grip to the string at rest
const FULL := .67 # and at full draw
const NOCKS := .18 # how near the string a hand with an arrow has to come
const LEAST := .08 # drawn less than this it does not shoot
const SLOWEST := 8. # an arrow's speed at no draw at all
const FASTEST := 52. # and at full draw, in m/s
const CLICKS := 5 # felt on the way to full draw
const DRAG := .0022
const ARROW := .75
# How steady you are. Every pair is a beginner, then somebody who has got good
const WANDER := [2.3, .14] # how far the aim drifts, in degrees
const SETTLES := [.95, .45] # seconds from full draw until it is as steady as it gets
const TIRES := [2.4, 7.] # seconds until the arms begin to shake
const STEADY := .42 # how much of the drift is left when it has settled
const LEARN_SHOT := .006 # how much every proper shot teaches, of what there is left to learn
const LEARN_HIT := .020 # and every one that hits something worth hitting
const LEARN_FAR := .0010 # more for each metre away it was

# --- Carrying
const BEHIND := .02 # a hand is over the shoulder from this far in front of the neck, and anywhere behind
const HIP_OUT := .24
const HIP_DOWN := .80 # below the eyes
const TAKES := .17 # a hand this near the handle of the sword at your side can draw it
const LIES := .22 # and take it up from the ground
const HIP_WIDE := .30 # a hand this near a hip can hang the shield there
const HIP_TALL := .36
const HIP_HANGS := Vector2(.50, .50) # the same for a sword that is let go of: looking down at the hip moves it out from under the hand
