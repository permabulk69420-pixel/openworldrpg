// Needles, ferns and grass: cut-out cards lit at their corners. LEVEL says for how far off: 0 has everything, 1 only the slow
// gusts and no torch, 2 stands still. There are a million corners in a wood, and SpaceWarp goes over each of them twice more.
// The last step to the screen has to be the engine's: VIEW_MATRIX is always the one of now, also where SpaceWarp asks for the
// place a leaf had in the frame before. Done here, no leaf would seem to move when the head turns.
#include "light.gdshaderinc"
#include "thing.gdshaderinc"
#ifdef BLADES
// Grass has no picture. UV.y is how far up a blade it is, UV.x whether the blade is dry.
const vec3 FOOT = vec3(.092, .114, .040);
const vec3 TIP = vec3(.190, .226, .072);
const vec3 DRY = vec3(.310, .262, .135);
#else
uniform sampler2D albedo : source_color, filter_linear_mipmap, repeat_enable;
#endif
uniform float thin = .55;
uniform float give = .35; // metres the tips move
uniform float lie = 0.; // how far low plants shade like the ground they cover
uniform vec3 tint = vec3(1.);
uniform float fewer = 0.; // metres off at which the last of the small plants have gone
varying vec3 glow;
varying vec3 mist;
varying float cut;

void vertex() {
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    float next = ready(MODEL_MATRIX, eye);
    if (swap.z < .5) {
        VERTEX += CUSTOM0.xyz * next;
    } else if (swap.z > 1.5) {
        VERTEX *= 1. - next;
    }
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 rest = at;
    if (fewer > 0.) {
        // Each goes at its own distance (world/growth.gd reckons the same), and sinks into the ground just before.
        vec3 foot = MODEL_MATRIX[3].xyz;
        float luck = fract(foot.x * .37 + foot.z * .73);
        float ends = fewer * (luck < .3 ? 1. : mix(.88, .30, (luck - .3) / .7));
        at.y -= max(0., at.y - foot.y) * smoothstep(ends * .80 - 1., ends - .6, distance(foot.xz, eye.xz));
    }
#if LEVEL == 0
    at += mix(blow(at, COLOR.g, COLOR.b, give), drift(at, COLOR.g, give), next);
#elif LEVEL == 1
    at += drift(at, COLOR.g, give) * (1. - next);
#endif
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    n = normalize(mix(n, normalize(MODEL_MATRIX[1].xyz), lie));
    float sun = sun_at(suns_of(INSTANCE_CUSTOM), VERTEX);
    float sky = sky_at(COLOR.a, COLOR.r, VERTEX);
    float tone = .82 + .36 * fract(COLOR.b * 7.31);
    // Leaves catch fire when the sun is behind them.
    float behind = max(0., dot(normalize(at - eye), sun_way));
    behind *= behind;
    vec3 l = lit(n, sun * (.35 + .65 * COLOR.r), sky, thin) + sun_light * sun * behind * behind * thin * vec3(.5, .6, .34);
#if LEVEL < 2
    l += by_lamps(n, sun_at(lamps_of(INSTANCE_CUSTOM), VERTEX));
#endif
#if LEVEL == 0
    l += by_torch(n, at) * (.45 + .55 * COLOR.r);
#endif
    glow = l * tone * tint;
#ifdef BLADES
    glow *= mix(mix(FOOT, TIP, UV.y), DRY * (.55 + .45 * UV.y), UV.x);
#endif
    vec4 haze_ = air(at, eye);
    // Drawn by the hundred over each other, so all that can be is done here.
    glow *= 1. - haze_.a;
    mist = haze_.rgb * haze_.a;
    // Far away the mipmaps thin the leaves out. Ask for less there.
    cut = mix(.42, .2, clamp(distance(at, eye) / 70., 0., 1.));
    if (swap.z > .5 && swap.z < 1.5) {
        cut = mix(cut, 1.01, next * next);
    }
#ifdef BLADES
    glow = seen(glow + mist);
#endif
    // The way it has gone as the plant itself sees it: its three axes are square to each other, but not always as long.
    mat3 own = mat3(MODEL_MATRIX);
    VERTEX += (at - rest) * own / vec3(dot(own[0], own[0]), dot(own[1], own[1]), dot(own[2], own[2]));
}

#ifdef BLADES
void fragment() {
    ALBEDO = glow;
}
#else
void fragment() {
#if LEVEL == 0
    vec4 t = texture(albedo, UV, -.6); // seen from below they are at a slant, and would blur
#else
    vec4 t = texture(albedo, UV);
#endif
#ifndef WHOLE
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = cut;
#endif
    ALBEDO = seen(t.rgb * glow + mist);
}
#endif
