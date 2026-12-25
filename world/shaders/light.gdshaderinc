// The one place that says how things are lit. The sun and sky reaching each point are baked through the trees by
// tools/build.py, the sun from five places on its way over. Colours, direction and how much each of the five counts are
// globals that world/day.gd sets by the hour. At night the moon takes the sun's place.
// SpaceWarp draws everything once more to see how it moves, and the globals are missing there. So no function may read
// them by itself: each is handed what it needs by the macro below it.
global uniform vec3 sun_way;
global uniform vec3 sun_light;
global uniform vec3 sky_light;
global uniform vec3 side_light;
global uniform vec3 ground_light;
global uniform vec4 haze; // colour, and how thick it is per metre
global uniform float fire_now; // fires never burn quite evenly
global uniform float dim; // how much of the world is seen while the book is open
global uniform vec3 suns; // how much the shadows of morning, midday and afternoon count now
global uniform vec2 lows; // and those of the low sun, early and late
global uniform float lamps_now; // are there lights in the windows
const vec3 FIRE = vec3(13., 5.2, 1.5); // where a light map is full of fire
const vec3 LAMP = vec3(17., 8.6, 2.9); // or of lamplight

// A light map is two pictures: the first three suns and the sky, then the two low suns, fire, and lamps.
float sun_by(vec4 a, vec4 b, vec3 high, vec2 low) {
    return dot(a.rgb, high) + dot(b.rg, low);
}
#define sun_in(a, b) sun_by(a, b, suns, lows)

// Plants, trees and fences carry the same for four places of their own, packed into a number each (tools/build.py).
vec4 suns_by(vec4 s, vec3 high, vec2 low) {
    s += 2048.5;
    vec4 a = floor(s * .25);
    vec4 b = floor(s * .0625);
    vec4 c = floor(s / 64.);
    vec4 d = floor(s / 192.);
    vec4 e = floor(s / 576.);
    return ((floor(s) - a * 4.) * high.x + (a - b * 4.) * high.y + (b - c * 4.) * high.z) / 3. + ((c - d * 3.) * low.x + (d - e * 3.) * low.y) * .5;
}
#define suns_of(s) suns_by(s, suns, lows)
vec4 lamps_of(vec4 s) {
    return floor((s + 2048.5) / 576.) / 6.;
}

// What the windows and lanterns of the town throw on something.
vec3 lamps_by(vec3 n, float much, float on) {
    return LAMP * (much * much * on * (.8 + .2 * n.y));
}
#define by_lamps(n, much) lamps_by(n, much, lamps_now)

// The torch that somebody carries, or has put down: where its flame is, and how strongly it burns. It throws no shadows.
global uniform vec4 torch;
const vec3 TORCH = vec3(5.6, 2.75, 1.02);
vec3 torch_by(vec3 n, vec3 at, vec4 t) {
    if (t.w <= 0.) {
        return vec3(0.);
    }
    vec3 to = t.xyz - at;
    float far = max(length(to), .25);
    float left = max(0., 1. - far / 20.);
    return TORCH * (t.w * left * left / (1. + .24 * far + .065 * far * far) * (.28 + .72 * max(0., dot(n, to) / far)));
}
#define by_torch(n, at) torch_by(n, at, torch)
// Where in the world the spot is that is being painted.
#define HERE (INV_VIEW_MATRIX * vec4(VERTEX, 1.)).xyz

// `sun` and `sky` are how much of each gets here, `thin` how much sun shines through from behind.
vec3 lit_by(vec3 n, float sun, float sky, float thin, vec3 way, vec3 sunny, vec3 over, vec3 beside, vec3 under) {
    // The eye opens up in the shade.
    sky = pow(sky, .55);
    float d = dot(n, way);
    vec3 around = n.y > 0. ? mix(beside, over, n.y) : mix(beside, under, -n.y);
    // The sky is brighter on the sun's side, which gives things shape in the shade.
    around *= .80 + .42 * d;
    // Sunlight that has bounced about under the trees.
    around = around * sky + under * (.16 + .4 * sun) * (1. - .5 * n.y);
    return sunny * sun * (max(d, 0.) + thin * max(-d, 0.)) + around;
}
#define lit(n, sun, sky, thin) lit_by(n, sun, sky, thin, sun_way, sun_light, sky_light, side_light, ground_light)

// Air between here and the eye, brighter towards the sun and thinner higher up.
vec4 air_by(vec3 at, vec3 eye, vec3 way, vec4 mist_) {
    vec3 to = at - eye;
    float far = length(to);
    float high = max(0., (at.y + eye.y) * .5);
    float thick = 1. - exp(-far * mist_.a * exp(-high * .0022));
    float glow = pow(max(0., dot(to / max(far, .01), way)), 6.);
    return vec4(mist_.rgb * (1. + 1.1 * glow), thick);
}
#define air(at, eye) air_by(at, eye, sun_way, haze)

// By night the eye loses its colours, except where a lamp or a fire is near.
global uniform float hushed;
vec3 hush(vec3 c, float much) {
    float l = dot(c, vec3(.25, .60, .15));
    return mix(c, l * vec3(.74, .94, 1.30), much * smoothstep(.20, .03, l));
}

// Bright light rolls off instead of clipping. `seen` is for the world, which goes dark behind the book. What is in the
// hands does not: that uses `held`.
vec3 seen_by(vec3 c) {
    c *= 1.17;
    return c * (1. + c * .20) / (1. + c * .66 + c * c * .215);
}
#define seen(c) (seen_by(hushed > 0. ? hush(c, hushed) : (c)) * dim)
#define held(c) seen_by(hushed > 0. ? hush(c, hushed) : (c))
