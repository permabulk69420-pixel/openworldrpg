// The one place that says how things are lit. The sun and sky reaching each point are baked
// through the trees by tools/build.py. Colours and direction are globals, so they can change.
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
const vec3 FIRE = vec3(13., 5.2, 1.5); // where a light map's blue is full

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

// Bright light rolls off instead of clipping. `seen` is for the world, which goes dark behind the book. What is in the
// hands does not: that uses `seen_by`.
vec3 seen_by(vec3 c) {
    c *= 1.17;
    return c * (1. + c * .20) / (1. + c * .66 + c * c * .215);
}
#define seen(c) (seen_by(c) * dim)
