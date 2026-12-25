shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, alpha_to_coverage;
// Needles, ferns and grass: cut-out cards lit at their corners. The engine does the last step to the screen itself, or
// SpaceWarp could not tell how far they moved.
#include "light.gdshaderinc"
#include "thing.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform float thin = .55;
uniform float give = .35; // metres the tips move
uniform float lie = 0.; // how far low plants shade like the ground they cover
uniform vec3 tint = vec3(1.);
uniform float fewer = 0.; // metres off at which most of the small plants have gone
varying vec3 glow;
varying vec3 mist;
varying float cut;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 swing = blow(at, COLOR.g, COLOR.b, give);
    at += swing;
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    n = normalize(mix(n, normalize(MODEL_MATRIX[1].xyz), lie));
    float sun = sun_at(suns_of(INSTANCE_CUSTOM), VERTEX);
    float sky = sky_at(COLOR.a, COLOR.r, VERTEX);
    float tone = .82 + .36 * fract(COLOR.b * 7.31);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    // Leaves catch fire when the sun is behind them.
    float behind = pow(max(0., dot(normalize(at - eye), sun_way)), 4.);
    glow = (lit(n, sun * (.35 + .65 * COLOR.r), sky, thin) + sun_light * sun * behind * thin * vec3(.5, .6, .34) + by_lamps(n, sun_at(lamps_of(INSTANCE_CUSTOM), VERTEX)) + by_torch(n, at) * (.45 + .55 * COLOR.r)) * tone * tint;
    vec4 haze_ = air(at, eye);
    // Drawn by the hundred over each other, so all that can be is done here.
    glow *= 1. - haze_.a;
    mist = haze_.rgb * haze_.a;
    float away = distance(at, eye);
    // Far away the mipmaps thin the leaves out. Ask for less there.
    cut = mix(.42, .2, clamp(away / 70., 0., 1.));
    if (fewer > 0.) {
        // Towards the end there are so many in a row that some can sink into the ground unseen.
        VERTEX.y *= clamp((1. - .7 * smoothstep(.25, .85, away / fewer) - fract(COLOR.b * 57.31)) * 7., 0., 1.);
    }
    // The swing as the plant itself sees it: its three axes are square to each other, but not always as long.
    mat3 own = mat3(MODEL_MATRIX);
    VERTEX += vec3(dot(swing, own[0]) / dot(own[0], own[0]), dot(swing, own[1]) / dot(own[1], own[1]), dot(swing, own[2]) / dot(own[2], own[2]));
}

void fragment() {
    vec4 t = texture(albedo, UV);
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = cut;
    ALPHA_ANTIALIASING_EDGE = .3;
    ALPHA_TEXTURE_COORDINATE = UV * 2048.; // how big the pictures are
    ALBEDO = seen(t.rgb * glow + mist);
}
