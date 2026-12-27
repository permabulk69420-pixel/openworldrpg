// What trees, rocks and plants share. INSTANCE_CUSTOM holds the sun and lamps at four places: up the
// height of a tree (tall > 0), or at the four corners of a rock. COLOR is its own occlusion, sway, phase,
// and the sky that reaches its foot.
uniform float tall = 0.;
uniform vec2 span = vec2(1.);
uniform float breeze = 1.;
// How far off this level of detail gives way to the next, and from where on it gets ready for that. CUSTOM0 is how far each
// corner has to go until then: at the end the one looks like the other. z says what else there is to do: 1 it goes up in
// needles, for a picture of it comes in its place, and 2 it shrinks into the ground, for nothing does.
uniform vec3 swap = vec3(0.);
const float SPREAD = .24; // world/growth.gd reckons the same
const float SPARE = 5.;

// 0 as it is, 1 all but the next one.
float ready(mat4 model, vec3 eye) {
    if (swap.x <= 0.) return 0.;
    vec2 foot = model[3].xz;
    float luck = fract(foot.x * .37 + foot.y * .73);
#ifdef BLADES
    float own = 1.; // a square of them at a time
#else
    float own = 1. + SPREAD * (.5 - luck);
#endif
    float to = swap.x * own - SPARE;
    return smoothstep(swap.z > .5 && swap.z < 1.5 ? swap.y * own : max(swap.y, to * .5), to, distance(foot, eye.xz));
}

float sun_at(vec4 s, vec3 v) {
    if (tall > 0.) {
        float h = clamp(v.y / tall, .06, .92);
        return h < .34 ? mix(s.x, s.y, (h - .06) / .28) : (h < .62 ? mix(s.y, s.z, (h - .34) / .28) : mix(s.z, s.w, (h - .62) / .30));
    }
    vec2 k = clamp(v.xz / span * .5 + .5, 0., 1.);
    return mix(mix(s.x, s.y, k.x), mix(s.z, s.w, k.x), k.y);
}

// Things stand in the shade of the ground they are on, and trees grow up out of it.
float sky_at(float shade, float own, vec3 v) {
    return tall > 0. ? own * mix(shade, 1., clamp(v.y / tall * 1.25, 0., 1.)) : own * shade;
}

// Slow gusts that roll through, and a quick flutter at the tips.
vec3 blow(vec3 at, float sway, float phase, float size) {
    float gust = sin(TIME * .55 - at.x * .045 - at.z * .03) * .5 + .5;
    float slow = sin(TIME * 1.1 + at.x * .3 + at.z * .23 + phase * 6.28);
    float quick = sin(TIME * 4.3 + phase * 37. + at.y * 1.7);
    vec2 push = vec2(.8, -.35) * (.35 + .9 * gust) * (.55 + .45 * slow) + vec2(.12, .16) * quick * (.3 + gust);
    return vec3(push.x, -.18 * abs(push.x), push.y) * sway * sway * size * breeze;
}

// Only the gusts, for what is further off.
vec3 drift(vec3 at, float sway, float size) {
    float gust = sin(TIME * .55 - at.x * .045 - at.z * .03) * .5 + .5;
    float push = (.35 + .9 * gust) * .55 * sway * sway * size * breeze;
    return vec3(.8, -.14, -.35) * push;
}
